"""Which tracked applications need action today, and a message to send for follow-ups."""
from datetime import date, datetime

FOLLOW_UP_DAYS = 7      # first follow-up a week after applying, then every week
GIVE_UP_DAYS = 30       # after a month with no reply, suggest moving on
SAVED_DAYS = 3          # a saved job not applied to within 3 days


def _day(value: str | None) -> date | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value[:10]).date()
    except ValueError:
        return None


def message(app: dict, name: str = "[Your name]") -> str:
    return (f"Subject: Following up on my application for {app['role']}\n\n"
            f"Dear Hiring Team,\n\n"
            f"I applied for the {app['role']} role at {app['company']} and wanted to check on the "
            "status of my application. I am still very interested in the role and happy to share "
            "anything else you need.\n\n"
            f"Thank you for your time.\n\nRegards,\n{name}")


def due(apps: list[dict], today: date | None = None) -> list[dict]:
    today = today or date.today()
    out = []
    for app in apps:
        status, applied = app["status"], _day(app["applied_on"])
        last = max(filter(None, [applied, _day(app.get("followed_up_on"))]), default=None)
        base = {"id": app["id"], "company": app["company"], "role": app["role"],
                "report_id": app.get("report_id"), "message": None}
        if status == "Applied" and applied and (today - applied).days >= GIVE_UP_DAYS:
            out.append({**base, "action": "move_on", "urgent": False,
                        "text": f"No reply for {(today - applied).days} days. Consider marking it "
                                "Rejected and putting your time into newer applications."})
        elif status == "Applied" and last and (today - last).days >= FOLLOW_UP_DAYS:
            days = (today - last).days
            what = "you applied" if last == applied else "your last follow-up"
            out.append({**base, "action": "follow_up", "urgent": True, "message": message(app),
                        "text": f"{days} days since {what} and no update. Send a short follow-up."})
        elif status == "Saved" and _day(app.get("created")) and (today - _day(app["created"])).days >= SAVED_DAYS:
            out.append({**base, "action": "apply", "urgent": True,
                        "text": f"Saved {(today - _day(app['created'])).days} days ago but not applied. "
                                "Many posts close within 2 to 3 weeks."})
        elif status in ("Online test", "Interview"):
            out.append({**base, "action": "prepare", "urgent": True,
                        "text": f"{status} stage. Download the interview prep pack from its report "
                                "and practise the mock interview."})
    out.sort(key=lambda r: not r["urgent"])
    return out
