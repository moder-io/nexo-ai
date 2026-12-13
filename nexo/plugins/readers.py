import os
from xml.etree import ElementTree

import httpx


def get(url, key="", params=None, headers=None):
    r = httpx.get(
        url,
        params=params,
        headers=headers or ({"Authorization": "Bearer " + key} if key else {}),
        timeout=12,
    )
    r.raise_for_status()
    return r.json()


def google():
    if os.getenv("GOOGLE_REFRESH_TOKEN"):
        r = httpx.post(
            "https://oauth2.googleapis.com/token",
            data=dict(
                client_id=os.environ["GOOGLE_CLIENT_ID"],
                client_secret=os.environ["GOOGLE_CLIENT_SECRET"],
                refresh_token=os.environ["GOOGLE_REFRESH_TOKEN"],
                grant_type="refresh_token",
            ),
        )
        r.raise_for_status()
        return r.json()["access_token"]
    return os.environ["GOOGLE_TOKEN"]


def calendar(q):
    from datetime import datetime, timezone

    rows = get(
        "https://www.googleapis.com/calendar/v3/calendars/primary/events",
        google(),
        dict(
            q=q,
            maxResults=15,
            timeMin=datetime.now(timezone.utc).isoformat(),
            singleEvents="true",
            orderBy="startTime",
        ),
    )
    return [(e["start"], e.get("summary")) for e in rows["items"]]


def gmail(q):
    token = google()
    url = "https://gmail.googleapis.com/gmail/v1/users/me/messages"
    return [
        get(url + "/" + e["id"], token, {"format": "metadata"})["snippet"]
        for e in get(url, token, dict(q=q, maxResults=5)).get("messages", [])
    ]


def drive(q):
    return get(
        "https://www.googleapis.com/drive/v3/files",
        google(),
        dict(
            q="trashed=false and name contains '" + q.replace("'", "") + "'",
            fields="files(name,webViewLink)",
            pageSize=15,
        ),
    )["files"]


def weather(q):
    place = get(
        "https://geocoding-api.open-meteo.com/v1/search", params={"name": q, "count": 1}
    )["results"][0]
    return get(
        "https://api.open-meteo.com/v1/forecast",
        params=dict(
            latitude=place["latitude"],
            longitude=place["longitude"],
            current="temperature_2m,precipitation,wind_speed_10m",
        ),
    )


def news(q):
    r = httpx.get(os.environ["RSS_URL"], timeout=10)
    r.raise_for_status()
    return [
        (x.findtext("title"), x.findtext("link"))
        for x in ElementTree.fromstring(r.content).iter("item")
        if q.casefold() in (x.findtext("title") or "").casefold()
    ][:15]


def register():
    for name, f, keys, desc in [
        ("agenda", calendar, [], "Próximos eventos de Google Calendar"),
        ("gmail", gmail, [], "Extractos de cinco correos"),
        ("drive", drive, [], "Buscar documentos por nombre"),
        ("tiempo", weather, [], "Tiempo actual por localidad · Open-Meteo"),
        ("noticias", news, ["RSS_URL"], "Titulares RSS"),
        (
            "github",
            lambda q: [
                (r["full_name"], r["html_url"])
                for r in get(
                    "https://api.github.com/search/repositories",
                    os.getenv("GITHUB_TOKEN"),
                    {"q": q, "per_page": 10},
                )["items"]
            ],
            [],
            "Buscar repositorios",
        ),
        (
            "buscar",
            lambda q: get(
                "https://api.search.brave.com/res/v1/web/search",
                params={"q": q, "count": 5},
                headers={"X-Subscription-Token": os.environ["BRAVE_KEY"]},
            )["web"]["results"],
            ["BRAVE_KEY"],
            "Búsqueda web Brave",
        ),
        (
            "casa",
            lambda q: [
                (e["entity_id"], e["state"])
                for e in get(
                    os.environ["HA_URL"].rstrip("/") + "/api/states",
                    os.environ["HA_TOKEN"],
                )
                if q in e["entity_id"]
            ],
            ["HA_URL", "HA_TOKEN"],
            "Estados de Home Assistant",
        ),
    ]:
        yield dict(
            name=name,
            version="1.0",
            description=desc,
            permissions=["network:read"],
            dependencies=["httpx"],
            tools=["/" + name],
            config=keys,
            run=f,
        )
