from ssh_panel.connections import Backoff


def test_doubles_to_cap_and_resets():
    b = Backoff(initial=2, maximum=60, jitter=0)
    assert [b.next_delay() for _ in range(7)] == [2, 4, 8, 16, 32, 60, 60]
    b.reset()
    assert b.next_delay() == 2


def test_jitter_stays_within_bounds():
    b = Backoff(initial=10, maximum=60, jitter=0.1)
    for _ in range(50):
        b.reset()
        assert 9 <= b.next_delay() <= 11
