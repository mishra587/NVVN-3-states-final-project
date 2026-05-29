import json
import time

from django.db import transaction
from django.db.models.signals import post_migrate
from django.dispatch import receiver
from django.utils import timezone
from django_celery_beat.models import IntervalSchedule, PeriodicTask, PeriodicTasks
from pytz import timezone as tz

from power.tasks.meritindia_tasks import fetch_all_states_current_task
from core.utils.logger import get_logger


logger = get_logger("MERIT-SIGNAL")


@receiver(post_migrate)
def setup_merit_load_sync_task(sender, **kwargs):
    if sender.name != "power":
        return

    try:
        time.sleep(1)

        with transaction.atomic():
            schedule = IntervalSchedule.objects.filter(
                every=5,
                period=IntervalSchedule.MINUTES,
            ).first()
            
            if not schedule:
                schedule = IntervalSchedule.objects.create(
                    every=5,
                    period=IntervalSchedule.MINUTES,
                )

            ist = tz("Asia/Kolkata")
            now = timezone.now().astimezone(ist)

            next_minute = (now.minute // 5 + 1) * 5
            if next_minute >= 60:
                start_time = now.replace(hour=(now.hour + 1) % 24, minute=0, second=0, microsecond=0)
            else:
                start_time = now.replace(minute=next_minute, second=0, microsecond=0)

            task, _ = PeriodicTask.objects.update_or_create(
                name="MERIT batch fetch all active states",
                defaults={
                    "task": "power.tasks.meritindia_tasks.fetch_all_states_current_task",
                    "interval": schedule,
                    "args": json.dumps([]),
                    "kwargs": json.dumps({}),
                    "enabled": True,
                    "start_time": start_time,
                    "description": "Fetch MERIT current load for all active states every 5 minutes",
                    "one_off": False,
                },
            )

            PeriodicTasks.update_changed()
            logger.info("MERIT batch scheduler updated: %s", task)

            if start_time <= now:
                fetch_all_states_current_task.delay()

    except Exception as exc:
        logger.error("Error setting up MERIT batch task: %s", exc, exc_info=True)
