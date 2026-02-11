from django.core.management.base import BaseCommand
from celery import chain
from loans.tasks import ingest_customer_data, ingest_loan_data


class Command(BaseCommand):
    help = 'Trigger data ingestion from Excel files via Celery background tasks'

    def handle(self, *args, **options):
        self.stdout.write('Dispatching data ingestion tasks to Celery...')

        # Chain tasks: customers must be ingested before loans (FK dependency)
        workflow = chain(
            ingest_customer_data.si(),
            ingest_loan_data.si(),
        )
        workflow.delay()

        self.stdout.write(self.style.SUCCESS(
            'Data ingestion tasks dispatched successfully. '
            'Check Celery worker logs for progress.'
        ))

