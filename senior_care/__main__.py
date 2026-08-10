from __future__ import annotations

import argparse
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Sequence

from .risk import assess_risk
from .simulator import Scenario, generate_scenario
from .streamer import stream_events


DEFAULT_NOW = datetime(2026, 8, 10, 12, 0, tzinfo=timezone(timedelta(hours=9)))


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="독거노인 생활안전 가상 센서 시뮬레이터")
    subparsers = parser.add_subparsers(dest="command", required=True)

    simulate_parser = subparsers.add_parser("simulate", help="가상 시나리오를 실행합니다.")
    simulate_parser.add_argument(
        "--scenario",
        choices=[scenario.value for scenario in Scenario],
        default=Scenario.NORMAL.value,
    )
    simulate_parser.add_argument("--seed", type=int, default=42)
    simulate_parser.add_argument("--now", type=datetime.fromisoformat, default=DEFAULT_NOW)
    simulate_parser.add_argument("--output", type=Path)

    stream_parser = subparsers.add_parser(
        "stream", help="가상 이벤트를 실행 중인 API에 실시간 전송합니다."
    )
    stream_parser.add_argument(
        "--scenario",
        choices=[scenario.value for scenario in Scenario],
        default=Scenario.NORMAL.value,
    )
    stream_parser.add_argument("--api-url", default="http://127.0.0.1:8000")
    stream_parser.add_argument("--resident-id", default="resident-001")
    stream_parser.add_argument("--count", type=int, default=12)
    stream_parser.add_argument("--interval", type=float, default=1.0)

    args = parser.parse_args(argv)
    if args.command == "stream":
        if args.count < 1 or args.interval < 0:
            parser.error("--count는 1 이상, --interval은 0 이상이어야 합니다.")
        events = stream_events(
            args.api_url,
            Scenario(args.scenario),
            count=args.count,
            interval=args.interval,
            resident_id=args.resident_id,
        )
        print(
            json.dumps(
                {
                    "scenario": args.scenario,
                    "api_url": args.api_url,
                    "sent_count": len(events),
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0

    scenario = Scenario(args.scenario)
    events = generate_scenario(scenario, args.now, seed=args.seed)
    away_until = args.now + timedelta(hours=3) if scenario is Scenario.AWAY else None
    assessment = assess_risk(events, args.now, away_until=away_until)

    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("w", encoding="utf-8") as output_file:
            for event in events:
                output_file.write(json.dumps(event.to_dict(), ensure_ascii=False) + "\n")

    result = {
        "scenario": scenario.value,
        "evaluated_at": args.now.isoformat(),
        "event_count": len(events),
        "assessment": assessment.to_dict(),
        "events": [event.to_dict() for event in events],
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
