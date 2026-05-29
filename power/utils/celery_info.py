from celery import current_app

def get_celery_queue_status() -> dict:
    inspector = current_app.control.inspect()
    active = inspector.active() or {} if inspector else {}
    scheduled = inspector.scheduled() or {} if inspector else {}
    reserved = inspector.reserved() or {} if inspector else {}

    active_count = sum(len(tasks) for tasks in active.values())
    scheduled_count = sum(len(tasks) for tasks in scheduled.values())
    reserved_count = sum(len(tasks) for tasks in reserved.values())

    return {
        "active_tasks": active_count,
        "scheduled_tasks": scheduled_count,
        "reserved_tasks": reserved_count,
    }
