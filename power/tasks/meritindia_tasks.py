import requests
import urllib3
from celery import shared_task
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from power.models.state import State
from power.services.historical_data import upsert_state_load_single
from core.utils.logger import get_logger
from power.utils.proxy import get_proxies


urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

logger = get_logger("MERIT-TASK")
session = requests.Session()
retry_strategy = Retry(
    total=3,
    backoff_factor=1,
    status_forcelist=[429, 500, 502, 503, 504],
)
adapter = HTTPAdapter(max_retries=retry_strategy)
session.mount("https://", adapter)
session.mount("http://", adapter)
proxies = get_proxies()

headers = {
    "User-Agent": "Mozilla/5.0",
    "Accept": "application/json",
}


def parse_merit_data(data: list) -> dict:
    if not data:
        return {}

    record = data[0]

    def _clean_val(val):
        val_str = str(val or "0").replace(",", "").strip()
        if val_str.startswith("(") and val_str.endswith(")"):
            return "-" + val_str[1:-1]
        return val_str

    demand = _clean_val(record.get("Demand"))
    isgs = _clean_val(record.get("ISGS"))
    import_data = _clean_val(record.get("ImportData"))

    return {
        "demand_mw": float(demand),
        "isgs_mw": float(isgs),
        "import_mw": float(import_data),
    }


def fetch_merit_state_snapshot(state_code: str, merit_code: str) -> dict:
    url = f"https://meritindia.in/StateWiseDetails/BindCurrentStateStatus?StateCode={merit_code}"
    
    parsed_data = {}
    error_msg = None
    
    try:
        response = session.get(
            url,
            headers=headers,
            timeout=(10, 45),
            verify=False,
            proxies=proxies,
        )
        response.raise_for_status()
        parsed_data = parse_merit_data(response.json())
    except Exception as exc:
        error_msg = str(exc)
        logger.warning("MERIT API request failed for %s: %s", state_code, exc)

    load_mw = None
    is_fallback = False

    if parsed_data:
        load_mw = parsed_data["demand_mw"]
    else:
        # Fallback to previous data (Either API returned empty or request failed)
        from power.models.historical_data import HistoricalData
        state = State.get_by_code(state_code)
        if state:
            latest_record = HistoricalData.get_latest(state)
            if latest_record:
                load_mw = float(latest_record.load_mw)
                is_fallback = True
                reason = "API error" if error_msg else "empty response"
                logger.warning("MERIT fallback triggered for %s (%s). Using previous value: %s MW", state_code, reason, load_mw)
        
    if load_mw is None:
        if error_msg:
            logger.error("No MERIT data (API error) and no fallback value for %s", state_code)
            raise requests.exceptions.RequestException(f"API Error and no fallback: {error_msg}")
        logger.error("No MERIT data (empty) and no fallback value for %s", state_code)
        return {}

    upsert_state_load_single(
        state_code=state_code,
        load_mw=load_mw,
        source="MERIT API (Fallback)" if is_fallback else "MERIT API",
        uploaded_by=None,
    )

    if not is_fallback:
        logger.info("MERIT load synced for %s: %s MW", state_code, load_mw)
    
    return parsed_data or {"demand_mw": load_mw, "is_fallback": True}


@shared_task(
    bind=True,
    autoretry_for=(requests.exceptions.RequestException,),
    retry_backoff=60,
    retry_kwargs={"max_retries": 5},
)
def fetch_merit_state_current_task(self, state_code: str, merit_code: str):
    try:
        return fetch_merit_state_snapshot(state_code=state_code, merit_code=merit_code)
    except requests.exceptions.Timeout:
        logger.warning(
            "MERIT timeout for %s. Retrying attempt %s",
            state_code,
            self.request.retries + 1,
        )
        raise


@shared_task(
    bind=True,
    autoretry_for=(requests.exceptions.RequestException,),
    retry_backoff=60,
    retry_kwargs={"max_retries": 5},
)
def fetch_all_states_current_task(self):
    states = State.get_active_states().exclude(merit_code__isnull=True).exclude(merit_code__exact="")

    from django.utils import timezone
    from core.utils.helper import make_ist
    from power.utils.timeblocks import get_state_block_minutes

    now = make_ist(timezone.now())
    current_minute = now.minute

    summary = {
        "total_active_states": states.count(),
        "states_processed_this_run": 0,
        "successful": 0,
        "failed": 0,
        "skipped": 0,
        "results": {},
    }

    for state in states:
        block_minutes = get_state_block_minutes(state)

        # Only fetch data if the current minute aligns with the state's block interval
        if current_minute % block_minutes != 0:
            summary["skipped"] += 1
            continue

        summary["states_processed_this_run"] += 1
        try:
            summary["results"][state.code] = fetch_merit_state_snapshot(
                state_code=state.code,
                merit_code=state.merit_code,
            )
            summary["successful"] += 1
        except Exception as exc:
            summary["failed"] += 1
            summary["results"][state.code] = {"error": str(exc)}
            # Only log stack trace for non-request errors or if fallback also failed
            logger.error("MERIT sync failed for %s: %s", state.code, exc)

    logger.info(
        "MERIT batch sync complete | total_active=%s processed=%s success=%s failed=%s skipped=%s",
        summary["total_active_states"],
        summary["states_processed_this_run"],
        summary["successful"],
        summary["failed"],
        summary["skipped"]
    )
    return summary
