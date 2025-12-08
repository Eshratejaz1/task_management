from celery import Celery
import os

# broker URL (Redis)
CELERY_BROKER_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
CELERY_RESULT_BACKEND = CELERY_BROKER_URL

celery = Celery('tasks', broker=CELERY_BROKER_URL, backend=CELERY_RESULT_BACKEND)

celery.autodiscover_tasks(['website.routes.tasks'])

celery.conf.task_routes = {
    'website.tasks.send_welcome_email': {'queue': 'emails'}
}

