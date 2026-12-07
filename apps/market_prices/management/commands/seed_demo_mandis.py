"""Idempotently seed Punjab & Haryana mandis and official price sources (no fabricated prices)."""

from django.core.management.base import BaseCommand, CommandError

from apps.market_prices.services import seed_starter_mandis_and_sources
from services.firebase.exceptions import FirebaseServiceError


class Command(BaseCommand):
    help = "Idempotently seed starter mandis and price sources into Firebase RTDB."

    def handle(self, *args, **options):
        try:
            counts = seed_starter_mandis_and_sources(actor_uid="cli_seed", actor_role="system")
        except FirebaseServiceError as exc:
            raise CommandError(str(exc)) from exc
        self.stdout.write(
            self.style.SUCCESS(f"Mandis & price sources seed complete: {counts}.")
        )
