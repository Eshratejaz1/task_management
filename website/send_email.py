from website.celery_app import celery
import time

@celery.task
def send_welcome_email(user_email):
    print(f"Preparing welcome email for: {user_email}")
    time.sleep(2)
    print(f"Welcome email sent to: {user_email}")
    return "Email sent"

