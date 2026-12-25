from statekeeper.certificates import CertificateEventStore


def sample_event(event_id="event-001", domain="example.com",
                 checked_at="2026-12-20T10:00:00Z",
                 status="OK", risk_score=10):
    return {
        "event_id": event_id,
        "domain": domain,
        "status": status,
        "checked_at": checked_at,
        "valid_to": "2027-03-20T00:00:00Z",
        "days_remaining": 90,
        "risk_level": "LOW",
        "risk_score": risk_score,
        "issuer": "Example CA",
        "miner_rank": 12,
        "miner_id": "6292",
        "miner_name": "TLS miner",
        "signal_hash": "0xsignal",
        "cost_usd": 0.01,
        "receipt_hash": "abc123",
        "verification_source": "telegraph-specialist",
    }


def test_record_certificate_event(tmp_path):
    store = CertificateEventStore(str(tmp_path / "certificates.db"))

    event = sample_event()

    assert store.record(event) is True

    history = store.history("example.com")

    assert len(history) == 1
    assert history[0]["event_id"] == "event-001"
    assert history[0]["miner_id"] == "6292"
    assert history[0]["miner_name"] == "TLS miner"
    assert history[0]["signal_hash"] == "0xsignal"
    assert history[0]["status"] == "OK"
    assert history[0]["miner_id"] == "6292"
    assert history[0]["miner_name"] == "TLS miner"
    assert history[0]["signal_hash"] == "0xsignal"


def test_duplicate_event_is_not_recorded_twice(tmp_path):
    store = CertificateEventStore(str(tmp_path / "certificates.db"))

    event = sample_event()

    assert store.record(event) is True
    assert store.record(event) is False

    assert len(store.history("example.com")) == 1


def test_certificate_history_preserves_every_scan(tmp_path):
    store = CertificateEventStore(str(tmp_path / "certificates.db"))

    first = sample_event(
        event_id="event-001",
        checked_at="2026-12-20T10:00:00Z",
        status="OK",
        risk_score=10,
    )

    second = sample_event(
        event_id="event-002",
        checked_at="2026-12-20T11:00:00Z",
        status="EXPIRING",
        risk_score=65,
    )

    assert store.record(first) is True
    assert store.record(second) is True

    history = store.history("example.com")

    assert len(history) == 2
    assert history[0]["status"] == "OK"
    assert history[1]["status"] == "EXPIRING"


def test_latest_returns_most_recent_certificate_event(tmp_path):
    store = CertificateEventStore(str(tmp_path / "certificates.db"))

    store.record(sample_event(
        event_id="event-001",
        checked_at="2026-12-20T10:00:00Z",
        status="OK",
    ))

    store.record(sample_event(
        event_id="event-002",
        checked_at="2026-12-20T11:00:00Z",
        status="EXPIRING",
        risk_score=65,
    ))

    latest = store.latest("example.com")

    assert latest is not None
    assert latest["event_id"] == "event-002"
    assert latest["status"] == "EXPIRING"


def test_latest_all_returns_latest_event_per_domain(tmp_path):
    store = CertificateEventStore(str(tmp_path / "certificates.db"))

    store.record(sample_event(
        event_id="event-001",
        domain="example.com",
        checked_at="2026-12-20T10:00:00Z",
    ))

    store.record(sample_event(
        event_id="event-002",
        domain="example.com",
        checked_at="2026-12-20T11:00:00Z",
        status="EXPIRING",
    ))

    store.record(sample_event(
        event_id="event-003",
        domain="another.com",
        checked_at="2026-12-20T10:30:00Z",
    ))

    latest = store.latest_all()

    assert len(latest) == 2

    by_domain = {event["domain"]: event for event in latest}

    assert by_domain["example.com"]["event_id"] == "event-002"
    assert by_domain["another.com"]["event_id"] == "event-003"


def test_certificate_events_persist_after_reopening_database(tmp_path):
    db_path = str(tmp_path / "certificates.db")

    first_store = CertificateEventStore(db_path)
    first_store.record(sample_event())

    second_store = CertificateEventStore(db_path)

    history = second_store.history("example.com")

    assert len(history) == 1
    assert history[0]["event_id"] == "event-001"