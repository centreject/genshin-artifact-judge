"""본 성유물을 Genshin Optimizer가 읽는 GOOD 형식으로 바꾼다.

형식: https://frzyc.github.io/genshin-optimizer/#/doc
"""

from collections.abc import Iterable

from gaj.parse import SETS, Artifact

STATS = {  # 이름이 다른 것만
    "em": "eleMas",
    "er_": "enerRech_",
    "cr_": "critRate_",
    "cd_": "critDMG_",
    "phys_dmg_": "physical_dmg_",
    "fire_dmg_": "pyro_dmg_",
    "water_dmg_": "hydro_dmg_",
    "wind_dmg_": "anemo_dmg_",
    "electric_dmg_": "electro_dmg_",
    "grass_dmg_": "dendro_dmg_",
    "ice_dmg_": "cryo_dmg_",
    "rock_dmg_": "geo_dmg_",
}
SET_KEYS = {s["name"]: "".join(map(str.capitalize, s["id"].split("_"))) for s in SETS}


def stat_key(key: str) -> str:
    return STATS.get(key, key)


def _subs(artifact: Artifact, active: bool) -> list[dict]:
    return [{"key": stat_key(sub.key), "value": sub.value} for sub in artifact.subs if sub.active == active]


def export(artifacts: Iterable[Artifact]) -> dict:
    return {
        "format": "GOOD",
        "version": 3,
        "source": "genshin-artifact-judge",
        "artifacts": [
            {
                "setKey": SET_KEYS[a.set],
                "slotKey": a.slot,
                "rarity": a.rarity,
                "level": a.level,
                "mainStatKey": stat_key(a.main.key),
                "location": "",  # 누가 끼고 있는지는 읽지 않는다
                "lock": a.locked,
                "astralMark": a.starred,
                "substats": _subs(a, active=True),
                "unactivatedSubstats": _subs(a, active=False),
            }
            for a in artifacts
        ],
    }
