from __future__ import annotations


FILES = {
    "/docs/onboarding_guide.md": "# Onboarding Guide\n\nWelcome to the platform.",
    "/docs/admin_guide.md": "# Admin Guide\n\nAdmin tasks and controls.",
    "/notes/release_checklist.txt": "Release checklist:\n- tests\n- docs\n- deploy",
}


DATABASE = {
    "users": {
        "usr_001": {"id": "usr_001", "name": "Alice Johnson", "status": "active"},
        "usr_002": {"id": "usr_002", "name": "Bob Smith", "status": "inactive"},
    },
    "tickets": {
        "t_100": {"id": "t_100", "title": "Onboarding issue", "status": "open"},
    },
}
