"""Run manually or from cron: python -m app.reminders"""
from .db import migrate
from .services import refresh_reminders

if __name__ == '__main__':
    migrate()
    print(f'Created {refresh_reminders()} notification(s)')
