import sender as s


class Uhr:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


def test_kuerzen_utf8():
    assert len(s.kuerzen("Ä" * 200)) <= s.MAX_TEXT_BYTES
    s.kuerzen("Ä" * 200).decode("utf-8")


def test_duty_cycle_wartet_statt_verwerfen():
    uhr, raus = Uhr(), []
    w = s.Funkwarteschlange(uhr, lambda m, t: raus.append(m))
    erlaubt = int(3600 * s.DUTY_CYCLE // s.AIRTIME_S)        # 120 Meldungen pro Stunde
    for i in range(erlaubt):
        w.neu(f"m{i}", b"x")
    uhr.t = 3500                                              # Budget der Stunde ist aufgebraucht
    for i in range(3):
        w.neu(f"n{i}", b"x")
    assert len(raus) == erlaubt and len(w.wartend) == 3 and not w.verworfen
    uhr.t = 3601                                              # die ersten Sendungen fallen heraus
    w.abarbeiten()
    assert len(raus) == erlaubt + 3 and not w.wartend


def test_zu_alte_meldungen_werden_verworfen():
    uhr, raus = Uhr(), []
    w = s.Funkwarteschlange(uhr, lambda m, t: raus.append(m))
    for i in range(int(3600 * s.DUTY_CYCLE // s.AIRTIME_S) + 1):
        w.neu(f"m{i}", b"x")
    uhr.t = s.MAX_ALTER_S + 1
    w.abarbeiten()
    assert w.verworfen == [f"m{int(3600 * s.DUTY_CYCLE // s.AIRTIME_S)}"]
