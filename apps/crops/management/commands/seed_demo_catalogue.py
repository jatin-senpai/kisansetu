"""Idempotently seed clearly labelled demo crop catalogue records into Firebase RTDB."""

from django.core.management.base import BaseCommand, CommandError

from apps.crops.services import seed_demo_catalogue
from services.firebase.exceptions import FirebaseServiceError


class Command(BaseCommand):
    help = "Idempotently seed starter demo crops, varieties, units, and quality grades into RTDB."

    def handle(self, *args, **options):
        try:
            counts = seed_demo_catalogue(actor_uid="cli_seed", actor_role="system")
        except FirebaseServiceError as exc:
            raise CommandError(str(exc)) from exc
        self.stdout.write(
            self.style.SUCCESS(f"Demo catalogue seed complete (new records added: {counts}).")
        )
