"""Regression coverage for maintained Zenless identity corrections."""

from __future__ import annotations

import itertools
import pathlib
import unittest

import helpers

from packbuilder import assemble, checks, manual, roster
from packbuilder.hashes import Folder
from packbuilder.settings import load_config, load_overrides

ROOT = pathlib.Path(__file__).resolve().parents[3]
FORMS = (
    (1601, "Sunbringer"),
    (1602, "Lindverne"),
    (1603, "CampusLead"),
    (1604, "Lindverne"),
    (1606, "Sunbringer"),
)
OLD_LEDGER = {"avatar:1601": "Sunbringer", "avatar:1602": "Lindverne", "avatar:1603": "CampusLead"}
FORM_NAMES = {"Sunbringer", "Lindverne", "CampusLead", "Dracaene"}
# Gachabase lists the Moonlit Promenade outfit once per form; the pack published it four times.
MOONLIT = {1601: "skin:3116011", 1602: "skin:3116021", 1603: "skin:3116031", 1606: "skin:3116061"}
MOONLIT_PUBLISHED = {
    "skin:3116011": "SunbringerSunbringer",
    "skin:3116021": "SunbringerSunbringerMoonlitPromenade",
    "skin:3116031": "Sunbringer2",
    "skin:3116061": "SunbringerSunbringerMoonlitPromenade2",
}


class SunbringerOverrideTest(unittest.TestCase):
    def assemble(self, order=FORMS, folders=(), ledger=OLD_LEDGER):
        characters = [
            roster.Character(key=f"avatar:{number}", name=name, **roster.keys_for(name))
            for number, name in order
        ]
        for character in characters:
            number = int(character.key.split(":")[1])
            if number in MOONLIT:
                character.outfits = [roster.Outfit(MOONLIT[number], "Sunbringer: Moonlit Promenade", f"art-{number}")]
        overrides = load_overrides(ROOT / "overrides/zenless.json")
        # Supply unrelated variants whose display-name corrections are validated too.
        characters += [
            roster.Character(key=f"fixture:{name}", name=name, **roster.keys_for(name))
            for name in overrides.display_names
            if name not in {c.name for c in characters}
        ]
        return assemble.assemble(
            load_config(ROOT / "config/zenless.json"), overrides, characters,
            list(folders), ledger, manual.Manual(),
        )

    def test_sunbringers_roster_forms_are_one_agent_despite_old_ledger_names(self):
        result = self.assemble()
        self.assertEqual(result.errors, [])
        forms = [v for v in result.variants if v.name in FORM_NAMES]
        self.assertEqual([v.name for v in forms], ["Sunbringer"])
        self.assertIsNone(forms[0].parent)
        self.assertEqual(forms[0].display, "Sunbringer")
        for number, _ in FORMS:
            self.assertEqual(result.ledger[f"avatar:{number}"], "Sunbringer")

    def test_form_folders_stay_with_the_canonically_named_agent_in_any_roster_order(self):
        folders = [
            Folder(name, name, helpers.component(ib))
            for name, ib in (
                ("Sunbringer", "00000001"),
                ("Lindverne", "00000002"),
                ("CampusLead", "00000003"),
                ("Dracaene", "00000004"),
            )
        ]
        for order in itertools.permutations(FORMS):
            for available in ([], folders, folders[1:]):
                with self.subTest(order=order, folders=[f.name for f in available]):
                    result = self.assemble(order, available)
                    self.assertEqual(result.errors, [])
                    forms = [v for v in result.variants if v.name in FORM_NAMES]
                    self.assertEqual([v.name for v in forms], ["Sunbringer"])
                    sunbringer = forms[0]
                    self.assertEqual(sunbringer.display, "Sunbringer")
                    self.assertEqual(set(sunbringer.aliases), FORM_NAMES - {"Sunbringer"})
                    self.assertEqual(
                        {e["hash"] for e in sunbringer.hashes if e["kind"] == "ib"},
                        {f.components[0]["ib"] for f in available},
                    )
                    self.assertTrue(all(e["variant"] == "Sunbringer" for e in sunbringer.hashes))

    def test_the_moonlit_promenade_outfits_are_one_outfit_in_any_roster_order(self):
        moonlit = Folder("SunbringerMoonlit", "SunbringerMoonlit", helpers.component("00000005"))
        for order in itertools.permutations(FORMS):
            for available in ([], [moonlit]):
                with self.subTest(order=order, folders=[f.name for f in available]):
                    result = self.assemble(order, available, {**OLD_LEDGER, **MOONLIT_PUBLISHED})
                    self.assertEqual(result.errors, [])
                    outfits = [v for v in result.variants if v.parent == "Sunbringer"]
                    self.assertEqual([v.name for v in outfits], ["SunbringerMoonlit"])
                    self.assertEqual(outfits[0].display, "Sunbringer: Moonlit Promenade")
                    self.assertEqual([e["hash"] for e in outfits[0].hashes if e["kind"] == "ib"], ["00000005"] if available else [])
                    for key in MOONLIT_PUBLISHED:
                        self.assertEqual(result.ledger[key], "SunbringerMoonlit")
        # The portrait is the first listed form's, as Sunbringer's own is.
        self.assertEqual(next(v for v in self.assemble().variants if v.name == "SunbringerMoonlit").image_url, "art-1601")

    def test_only_the_duplicate_published_ids_are_explicitly_retired(self):
        overrides = load_overrides(ROOT / "overrides/zenless.json")
        result = self.assemble(ledger={**OLD_LEDGER, **MOONLIT_PUBLISHED})
        previous = [{"internalName": name} for name in {**OLD_LEDGER, **MOONLIT_PUBLISHED}.values()]
        current = [{"internalName": v.name} for v in result.variants]
        self.assertEqual(
            set(overrides.retired),
            {"Lindverne", "CampusLead"} | set(MOONLIT_PUBLISHED.values()),
        )
        self.assertEqual(checks.guard(previous, {}, current, {}, overrides.retired, []), [])
        self.assertTrue(checks.guard(previous, {}, current, {}, [], []))


if __name__ == "__main__":
    unittest.main()
