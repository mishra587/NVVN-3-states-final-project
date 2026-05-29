from django.core.management.base import BaseCommand
from power.models import State, Status
from power.data.states_data import states_data


class Command(BaseCommand):
    help = "Bulk seed all Indian states"

    def handle(self, *args, **options):

        existing_codes = set(
            State.objects.values_list("code", flat=True)
        )

        new_states = []

        for state in states_data:
            if state["code"] not in existing_codes:
                new_states.append(
                    State(
                        **state,
                        status=Status.UPCOMING,
                        is_active=True,
                    )
                )

        State.objects.bulk_create(new_states)

        self.stdout.write(
            self.style.SUCCESS(
                f"Inserted {len(new_states)} new states successfully"
            )
        )
