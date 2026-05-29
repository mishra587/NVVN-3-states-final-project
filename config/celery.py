# import os
# import platform
# from celery import Celery
# from celery.signals import beat_init, worker_ready
# import logging

# logger = logging.getLogger(__name__)

# os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

# app = Celery("config")

# # ✅ Add pickle configuration BEFORE config_from_object
# app.conf.update(
#     task_serializer='pickle',
#     result_serializer='pickle',
#     accept_content=['pickle', 'json'],
#     task_track_started=True,
# )

# app.config_from_object("django.conf:settings", namespace="CELERY")
# app.autodiscover_tasks([
#     "power.tasks.train_xgb_model_task",
#     "power.tasks.train_state_load_model",
#     "power.tasks.train_state_prophet_model_task",
#     "power.tasks.meritindia_tasks",
# ])

# app.conf.enable_utc = True
# app.conf.timezone = "Asia/Kolkata"

# # ⚠️ Windows compatibility
# if platform.system() == "Windows":
#     app.conf.worker_pool = "solo"
#     app.conf.worker_concurrency = 1
# else:
#     app.conf.worker_concurrency = 4  # Adjust based on your CPU cores

# # 🔥 REQUIRED FOR django_celery_beat
# app.conf.beat_scheduler = "django_celery_beat.schedulers:DatabaseScheduler"
# app.conf.beat_max_loop_interval = 5

# # ✅ Empty schedule (use database scheduler)
# app.conf.beat_schedule = {}

# # ✅ Debug signals
# @beat_init.connect
# def beat_initialized(sender, **kwargs):
#     logger.info("Celery Beat initialized and ready to send tasks")

# @worker_ready.connect
# def worker_ready_handler(sender, **kwargs):
#     logger.info("Celery Worker ready and waiting for tasks")







import os
import platform
from celery import Celery
from celery.signals import beat_init, worker_ready
import logging

logger = logging.getLogger(__name__)

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

app = Celery("config")

# ✅ Serializer config
app.conf.update(
    task_serializer="pickle",
    result_serializer="pickle",
    accept_content=["pickle", "json"],
    task_track_started=True,
)

app.config_from_object("django.conf:settings", namespace="CELERY")

# ✅ Autodiscover
app.autodiscover_tasks([
    "power.tasks.train_xgb_model_task",
    "power.tasks.train_state_prophet_model_task",
    "power.tasks.meritindia_tasks",
    "power.tasks.forecast_tasks",
    "power.tasks.nightly_dispatcher",
])

# ✅ Queue routing (IMPORTANT)
app.conf.task_routes = {
    "power.tasks.train_state_prophet_model_task.train_state_prophet_task": {"queue": "training"},
    "power.tasks.train_xgb_model_task.train_xgb_model_task": {"queue": "training"},
    "power.tasks.meritindia_tasks.*": {"queue": "default"},
}

# ✅ Timezone
app.conf.enable_utc = True
app.conf.timezone = "Asia/Kolkata"

# ⚠️ OS-specific config
if platform.system() == "Windows":
    app.conf.worker_pool = "solo"
    app.conf.worker_concurrency = 1
else:
    app.conf.worker_concurrency = 4

# 🔥 MEMORY + STABILITY FIXES (VERY IMPORTANT)
app.conf.worker_max_tasks_per_child = 1
app.conf.worker_prefetch_multiplier = 1
app.conf.task_acks_late = True
app.conf.worker_send_task_events = False
app.conf.task_time_limit = 3600
app.conf.task_soft_time_limit = 3500

# 🔥 Beat config
app.conf.beat_scheduler = "django_celery_beat.schedulers:DatabaseScheduler"
app.conf.beat_max_loop_interval = 5

# ✅ Default schedule
from celery.schedules import crontab
if not hasattr(app.conf, "beat_schedule") or app.conf.beat_schedule is None:
    app.conf.beat_schedule = {}
app.conf.beat_schedule.update({
    "save-daily-forecast-at-23-59": {
        "task": "power.tasks.forecast_tasks.save_daily_forecast_all_states",
        "schedule": crontab(hour=23, minute=59),
    },
})

# ✅ Debug signals
@beat_init.connect
def beat_initialized(sender, **kwargs):
    logger.info("Celery Beat initialized and ready to send tasks")


@worker_ready.connect
def worker_ready_handler(sender, **kwargs):
    logger.info("Celery Worker ready and waiting for tasks")
