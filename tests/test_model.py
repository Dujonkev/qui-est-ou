"""Le raisonnement, avec des situations vécues."""

from datetime import UTC, datetime, timedelta

from custom_components.qui_est_ou.model import (
    CAMERA,
    LIGHT,
    MOTION,
    PHONE,
    WORN,
    Person,
    PersonClue,
    RoomClue,
    Settings,
    update,
)

NOW = datetime(2026, 12, 25, 20, 0, tzinfo=UTC)
NO_DELAY = Settings(delay=timedelta(0))


def run(people, clues, now=NOW, settings=NO_DELAY):
    """Un calcul."""
    update(people, clues, now, settings)
    return [person.room for person in people]


def watch(room, distance=1.0):
    """Une montre entendue."""
    return PersonClue(room, WORN, "watch", distance)


def phone(room, distance=1.0):
    """Un téléphone entendu."""
    return PersonClue(room, PHONE, "phone", distance)


def test_watch_beats_forgotten_phone():
    """Le téléphone est resté dans la cuisine, la montre est au salon."""
    kim = Person("kim", clues=[phone("cuisine"), watch("salon")])
    assert run([kim], []) == ["salon"]


def test_motion_of_someone_else_is_ignored():
    """L'autre est dans la chambre : le mouvement de la chambre est pour elle."""
    kim = Person("kim", clues=[watch("salon", 4)])
    other = Person("other", clues=[watch("chambre")])
    assert run([kim, other], [RoomClue("chambre", MOTION, "m")]) == ["salon", "chambre"]


def test_person_without_device_gets_the_unexplained_clue():
    """Sans montre, on prend la pièce que personne d'autre n'explique."""
    kim = Person("kim", clues=[watch("salon")])
    other = Person("other")
    clues = [RoomClue("salon", CAMERA, "c"), RoomClue("chambre", MOTION, "m")]
    assert run([kim, other], clues) == ["salon", "chambre"]


def test_bathroom_light_when_alone():
    """Seul, lumière de la salle de bain allumée, montre entendue de loin au salon."""
    kim = Person("kim", clues=[watch("salon", 6)])
    assert run([kim], [RoomClue("sdb", LIGHT, "l")]) == ["sdb"]


def test_forgotten_light_does_not_move_someone_seated():
    """Lumière oubliée, mais caméra et montre sont d'accord sur le salon."""
    kim = Person("kim", clues=[watch("salon")])
    clues = [RoomClue("sdb", LIGHT, "l"), RoomClue("salon", CAMERA, "c")]
    assert run([kim], clues) == ["salon"]


def test_delay_before_moving():
    """Un passage de deux secondes ne change rien."""
    settings = Settings(delay=timedelta(seconds=5))
    kim = Person("kim", clues=[watch("salon")])
    assert run([kim], [], NOW, settings) == ["salon"]
    kim.clues = [watch("cuisine")]
    assert run([kim], [], NOW + timedelta(seconds=2), settings) == ["salon"]
    assert run([kim], [], NOW + timedelta(seconds=8), settings) == ["cuisine"]
    assert kim.previous == "salon"
    assert kim.since == NOW + timedelta(seconds=8)


def test_no_clue_keeps_then_forgets():
    """Assis sans bouger : on garde la pièce, puis on avoue ne plus savoir."""
    kim = Person("kim", clues=[watch("salon")])
    run([kim], [])
    kim.clues = []
    assert run([kim], [], NOW + timedelta(minutes=10)) == ["salon"]
    assert kim.confidence <= 30
    assert run([kim], [], NOW + timedelta(minutes=31)) == [None]
    assert kim.confidence == 0


def test_away():
    """Dehors, aucune pièce, même si une caméra voit quelqu'un."""
    kim = Person("kim", clues=[watch("salon")])
    run([kim], [])
    kim.home = False
    assert run([kim], [RoomClue("salon", CAMERA, "c")]) == [None]


def test_agreement_raises_confidence():
    """Deux indices d'accord valent mieux que deux indices contraires."""
    agree = Person("a", clues=[watch("salon")])
    run([agree], [RoomClue("salon", CAMERA, "c")])
    disagree = Person("b", clues=[watch("salon")])
    run([disagree], [RoomClue("cuisine", CAMERA, "c")])
    assert agree.confidence > disagree.confidence
