"""Le raisonnement : à partir d'indices, dans quelle pièce est chaque personne ?

Ce module ne dépend pas de Home Assistant, il se teste seul.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import datetime, timedelta

# Poids de départ de chaque indice.
WORN = "worn"
PHONE = "phone"
CAMERA = "camera"
MOTION = "motion"
LIGHT = "light"
WEIGHTS = {CAMERA: 5.0, MOTION: 2.0, LIGHT: 4.0}

# Seul à la maison : les capteurs qui ne savent pas qui ils voient parlent forcément de lui.
ALONE = 1.5
# Capteur éteint depuis peu.
FADING = 0.6
# Avantage de la pièce actuelle, pour ne pas sauter d'une pièce à l'autre.
INERTIA = 1.5
MIN_SCORE = 1.0
FULL_SCORE = 6.0
# Certitude de quelqu'un qui dort, sans indice depuis longtemps.
ASLEEP = 20


def bluetooth_weight(kind: str, distance: float | None) -> float:
    """Plus l'appareil est près du récepteur, plus l'indice compte."""
    if distance is None:
        weight = 4.0
    elif distance <= 2:
        weight = 6.0
    elif distance <= 5:
        weight = 4.0
    else:
        weight = 2.0
    # Un téléphone se pose, une montre reste au poignet.
    return weight if kind == WORN else weight / 2


@dataclass(frozen=True)
class RoomClue:
    """Un capteur de pièce, qui voit quelqu'un sans savoir qui."""

    room: str
    kind: str
    source: str
    fading: bool = False


@dataclass(frozen=True)
class PersonClue:
    """Un appareil porté par une personne, entendu dans une pièce."""

    room: str
    kind: str
    source: str
    distance: float | None = None


@dataclass(frozen=True)
class RoomInfo:
    """Ce qu'on sait d'une pièce en plus de ses indices."""

    # Nombre de personnes vues par les caméras, None si aucune ne compte.
    people: int | None = None
    bedroom: bool = False


NO_INFO = RoomInfo()


@dataclass
class Person:
    """État suivi pour une personne."""

    key: str
    home: bool = True
    clues: list[PersonClue] = field(default_factory=list)
    room: str | None = None
    previous: str | None = None
    since: datetime | None = None
    confidence: int = 0
    reasons: list[RoomClue | PersonClue] = field(default_factory=list)
    seen: datetime | None = None
    _candidate: str | None = None
    _candidate_since: datetime | None = None

    @property
    def own_scores(self) -> dict[str, float]:
        """Ce que disent ses appareils, sans les capteurs de pièce."""
        scores: dict[str, float] = {}
        for clue in self.clues:
            scores[clue.room] = scores.get(clue.room, 0) + bluetooth_weight(
                clue.kind, clue.distance
            )
        return scores

    @property
    def own_room(self) -> str | None:
        """Pièce donnée par ses seuls appareils, si elle est nette."""
        scores = self.own_scores
        best = max(scores, key=scores.__getitem__, default=None)
        return best if best is not None and scores[best] >= 3 else None


@dataclass(frozen=True)
class Settings:
    """Délais réglables."""

    delay: timedelta = timedelta(seconds=5)
    hold: timedelta = timedelta(minutes=30)


def _explained(person: Person, others: Iterable[Person], clue: RoomClue, info: RoomInfo) -> bool:
    """Vrai si les autres, situés par leurs appareils, suffisent à expliquer cet indice."""
    if clue.room in person.own_scores:
        return False
    known = sum(other.home and other.own_room == clue.room for other in others)
    if not known:
        return False
    # La caméra voit plus de monde que les personnes déjà situées ici : il reste quelqu'un.
    return not (clue.kind == CAMERA and info.people is not None and info.people > known)


def score(person: Person, clues: Iterable[RoomClue], alone: bool) -> dict[str, float]:
    """Note chaque pièce pour une personne, sans les indices déjà expliqués par les autres."""
    scores = person.own_scores
    for clue in clues:
        weight = WEIGHTS[clue.kind] * (FADING if clue.fading else 1)
        if alone:
            weight *= ALONE
        scores[clue.room] = scores.get(clue.room, 0) + weight
    if person.room in scores:
        scores[person.room] += INERTIA
    return scores


def _set_room(person: Person, room: str | None, now: datetime) -> None:
    if room == person.room and person.since is not None:
        return
    if person.room is not None:
        person.previous = person.room
    person.room, person.since = room, now


def update(
    people: list[Person],
    clues: list[RoomClue],
    now: datetime,
    settings: Settings,
    rooms: Mapping[str, RoomInfo] | None = None,
) -> None:
    """Met à jour la pièce de tout le monde."""
    alone = sum(person.home for person in people) <= 1
    rooms = rooms or {}
    # Les indices se trient tous avant les décisions : l'ordre des personnes ne change rien.
    own_clues = {
        person.key: [
            clue
            for clue in clues
            if not _explained(
                person,
                [other for other in people if other is not person],
                clue,
                rooms.get(clue.room, NO_INFO),
            )
        ]
        for person in people
        if person.home
    }
    for person in people:
        if not person.home:
            _set_room(person, None, now)
            person.confidence, person.reasons = 0, []
            person.seen = person._candidate = None
            continue
        kept = own_clues[person.key]
        scores = score(person, kept, alone)
        best = max(scores, key=scores.__getitem__, default=None)
        if best is None or scores[best] < MIN_SCORE:
            person.reasons = []
            person._candidate = None
            # Plus aucun indice : il n'a sans doute pas bougé, mais on en est de moins en moins sûr.
            info = rooms.get(person.room, NO_INFO)
            if info.people is None and any(clue.room == person.room for clue in clues):
                # Toujours du monde ici, sans savoir combien : il peut très bien être resté.
                person.seen = now
            if person.seen is not None and now - person.seen < settings.hold:
                person.confidence = min(person.confidence, 30)
            elif person.seen is not None and info.bedroom:
                # Il dort : on le garde ici jusqu'à ce qu'un indice le montre ailleurs.
                person.confidence = min(person.confidence, ASLEEP)
            else:
                _set_room(person, None, now)
                person.confidence = 0
            continue
        person.seen = now
        if best != person.room and person.room is not None:
            if person._candidate != best:
                person._candidate, person._candidate_since = best, now
            if now - person._candidate_since < settings.delay:
                continue
        person._candidate = None
        _set_room(person, best, now)
        second = max((value for room, value in scores.items() if room != best), default=0)
        share = scores[best] / (scores[best] + second)
        strength = min(1, scores[best] / FULL_SCORE)
        person.confidence = max(5, min(99, round(share * strength * 20) * 5))
        person.reasons = [
            *(clue for clue in person.clues if clue.room == best),
            *(clue for clue in kept if clue.room == best),
        ]
