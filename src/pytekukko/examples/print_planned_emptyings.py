#!/usr/bin/env python3

# Copyright 2021 Ville Skyttä

"""Print collection schedules."""

import argparse
import asyncio
import json
import sys
from datetime import UTC, datetime, timedelta

from ical.calendar import Calendar
from ical.calendar_stream import EncodeOptions, IcsCalendarStream
from ical.event import Event
from ical.types import ExtraProperty, Uri

import pytekukko
from pytekukko.examples import example_argparser, example_client, save_token


def argparser() -> argparse.ArgumentParser:
    """Return an argument parser for the example.

    This is a separate function to facilitate shtab generated completions.
    """
    argparser = example_argparser(__doc__)
    _ = argparser.add_argument(
        "-i", "--icalendar", action="store_true", help="output iCalendar"
    )
    return argparser


async def run_example() -> None:
    """Run the example."""
    args = argparser().parse_args()

    client, cookie_jar, cookie_jar_path, token_path = example_client(args)

    async with client.session:
        infos = await client.emptying_infos()
        info_contracts = await asyncio.gather(*(client.contracts(i.id) for i in infos))
        data = await asyncio.gather(
            *(
                client.contract(contract.customer_id, contract.position)
                for info_contract in info_contracts
                for contract in info_contract
            )
        )
        if not token_path:
            await client.logout()

    if args.icalendar:
        now = datetime.now(tz=UTC)
        cal = Calendar(
            method="PUBLISH",
            prodid=f"pytekukko/{pytekukko.__version__}",
            x_wr_timezone="Europe/Helsinki",  # type: ignore[mypy:call-arg] # mypy for some reason sees only the x-wr-timezone alias
            name=["Jätekukko planned emptyings"],
            url=Uri(
                "https://asiointi.jatekukko.fi/e-services/jatekukko/emptying-infos"
            ),
        )
        cal.extras = [
            ExtraProperty(
                name="X-WR-CALNAME",
                value=cal.name[0],
            )
        ]
        for contract in data:
            if not contract.all_emptyings:
                continue
            for emptying in contract.all_emptyings.planned:
                event = Event(
                    dtstamp=now,
                    # Making use of the "pos" here is in a way similar to the customer
                    # number above, but seems more benign. So keep using it, also for
                    # backwards compatibility. Aside, might not be that great to have
                    # the date here in the UID, in case it changes...
                    uid=f"pytekukko-{contract.position}-{emptying.emptying_date}@scop.github.io",
                    summary=contract.name,
                    url=cal.url,
                    start=emptying.emptying_date,
                    end=emptying.emptying_date + timedelta(days=1),
                )
                cal.events.append(event)
        _ = sys.stdout.buffer.write(
            IcsCalendarStream.calendar_to_ics(
                cal, options=EncodeOptions(crlf=True)
            ).encode("utf-8")
        )
    else:
        print(  # noqa: T201 # intentional
            json.dumps(
                [
                    {
                        "name": contract.name,
                        "emptying_date": [
                            emptying.emptying_date.isoformat()
                            for emptying in contract.all_emptyings.planned
                        ],
                    }
                    for contract in data
                    if contract.all_emptyings and contract.all_emptyings.planned
                ]
            )
        )

    if cookie_jar_path:
        cookie_jar.save(cookie_jar_path)
    if token_path:
        save_token(client.token, token_path)


def main() -> None:
    """Run example in event loop."""
    asyncio.run(run_example())


if __name__ == "__main__":
    main()
