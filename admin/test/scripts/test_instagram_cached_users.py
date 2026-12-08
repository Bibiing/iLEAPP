"""Synthetic unit tests for scripts/artifacts/instagramCachedUsers.py.

Constructs minimal NSKeyedArchiver binary plists with synthetic values mirroring
the two Instagram cache layouts (ranking entity cache and shared user bootstrap).
"""
import os
import pathlib
import plistlib
import shutil
import sys
import tempfile
import unittest

REPO_ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT))

from scripts.artifacts import instagramCachedUsers as module  # pylint: disable=wrong-import-position
from scripts.context import Context  # pylint: disable=wrong-import-position
from scripts.search_files import FileSeekerDir  # pylint: disable=wrong-import-position

RANKING_REL = (
    "private/var/mobile/Containers/Data/Application/11111111-2222-3333-4444-555555555555/"
    "Library/Caches/90000000001/ig-ranking-data/"
    "ig-ranking-data-ig-ranking-entity-ids-to-entities-and-additional-user-info.plist"
)
BOOTSTRAP_REL = (
    "private/var/mobile/Containers/Shared/AppGroup/AAAAAAAA-BBBB-CCCC-DDDD-EEEEEEEEEEEE/"
    "90000000001/user_bootstrap/shared_bootstraps.plist"
)


def _ns_dict_class():
    return {"$classname": "NSDictionary", "$classes": ["NSDictionary", "NSObject"]}


def _build_ranking_archive():
    """NSKeyedArchiver plist containing a wrapped userDict and a direct user dict.

    Includes:
    - Numeric pk + userName/fullName inside NSDictionary<NSString *, id>*userDict
    - Duplicate of the same user (must be deduplicated within the same file)
    - String pk + username without fullName
    - Incomplete entry missing username (must be skipped)
    """
    objects = [
        "$null",                                                # 0
        {                                                       # 1: root dict
            "$class": plistlib.UID(17),
            "NS.keys": [plistlib.UID(2), plistlib.UID(3), plistlib.UID(4), plistlib.UID(5)],
            "NS.objects": [plistlib.UID(6), plistlib.UID(6), plistlib.UID(12), plistlib.UID(15)],
        },
        "entity_shared",                                        # 2
        "entity_shared_dup",                                    # 3
        "entity_second",                                        # 4
        "entity_incomplete",                                    # 5
        {                                                       # 6: wrapper holding userDict
            "$class": plistlib.UID(18),
            "pk": plistlib.UID(8),
            "NSDictionary<NSString *, id>*userDict": plistlib.UID(7),
        },
        {                                                       # 7: userDict NSDictionary
            "$class": plistlib.UID(17),
            "NS.keys": [plistlib.UID(9), plistlib.UID(10), plistlib.UID(11)],
            "NS.objects": [plistlib.UID(8), plistlib.UID(19), plistlib.UID(20)],
        },
        100000001,                                              # 8: numeric pk
        "pk",                                                   # 9
        "userName",                                             # 10
        "fullName",                                             # 11
        {                                                       # 12: second user (lowercase keys, no full name)
            "$class": plistlib.UID(17),
            "NS.keys": [plistlib.UID(9), plistlib.UID(13)],
            "NS.objects": [plistlib.UID(14), plistlib.UID(21)],
        },
        "username",                                             # 13
        "987654321",                                            # 14: string pk
        {                                                       # 15: missing username -> ignored
            "$class": plistlib.UID(17),
            "NS.keys": [plistlib.UID(9)],
            "NS.objects": [plistlib.UID(16)],
        },
        "555555",                                               # 16
        _ns_dict_class(),                                       # 17
        {"$classname": "IGRankingEntity", "$classes": ["IGRankingEntity", "NSObject"]},  # 18
        "shared_user",                                          # 19
        "Shared User",                                          # 20
        "alice_cache",                                          # 21
    ]
    return {
        "$version": 100000,
        "$archiver": "NSKeyedArchiver",
        "$top": {"root": plistlib.UID(1)},
        "$objects": objects,
    }


def _build_bootstrap_archive():
    """NSKeyedArchiver plist for shared_bootstraps.plist with an overlapping user record."""
    objects = [
        "$null",                                                # 0
        {                                                       # 1: root dict
            "$class": plistlib.UID(12),
            "NS.keys": [plistlib.UID(2), plistlib.UID(3)],
            "NS.objects": [plistlib.UID(4), plistlib.UID(8)],
        },
        "u1",                                                   # 2
        "u2",                                                   # 3
        {                                                       # 4: shared user again (kept as separate source row)
            "$class": plistlib.UID(12),
            "NS.keys": [plistlib.UID(5), plistlib.UID(6), plistlib.UID(7)],
            "NS.objects": [plistlib.UID(13), plistlib.UID(14), plistlib.UID(15)],
        },
        "pk",                                                   # 5
        "username",                                             # 6
        "full_name",                                            # 7
        {                                                       # 8: bootstrap-only user
            "$class": plistlib.UID(12),
            "NS.keys": [plistlib.UID(5), plistlib.UID(6), plistlib.UID(7)],
            "NS.objects": [plistlib.UID(9), plistlib.UID(10), plistlib.UID(11)],
        },
        "444444444",                                            # 9
        "bob_bootstrap",                                        # 10
        "Bob Bootstrap",                                        # 11
        _ns_dict_class(),                                       # 12
        "100000001",                                            # 13
        "shared_user",                                          # 14
        "Shared User",                                          # 15
    ]
    return {
        "$version": 100000,
        "$archiver": "NSKeyedArchiver",
        "$top": {"root": plistlib.UID(1)},
        "$objects": objects,
    }


def _build_unreferenced_fallback_archive():
    """NSKeyedArchiver where $top resolves to an empty dict, forcing raw $objects fallback."""
    objects = [
        "$null",                                                # 0
        {                                                       # 1: empty root reached from $top
            "$class": plistlib.UID(9),
            "NS.keys": [],
            "NS.objects": [],
        },
        {                                                       # 2: unreferenced user record in $objects
            "$class": plistlib.UID(9),
            "NS.keys": [plistlib.UID(3), plistlib.UID(4), plistlib.UID(5)],
            "NS.objects": [plistlib.UID(6), plistlib.UID(7), plistlib.UID(8)],
        },
        "pk",                                                   # 3
        "userName",                                             # 4
        "fullName",                                             # 5
        "314159",                                               # 6
        "fallback_user",                                        # 7
        "Fallback User",                                        # 8
        _ns_dict_class(),                                       # 9
    ]
    return {
        "$version": 100000,
        "$archiver": "NSKeyedArchiver",
        "$top": {"root": plistlib.UID(1)},
        "$objects": objects,
    }


class InstagramCachedUsersTests(unittest.TestCase):

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        self.data_dir = os.path.join(self.tmpdir, "data")
        self.ranking_path = os.path.join(self.data_dir, *RANKING_REL.split("/"))
        self.bootstrap_path = os.path.join(self.data_dir, *BOOTSTRAP_REL.split("/"))
        os.makedirs(os.path.dirname(self.ranking_path), exist_ok=True)
        os.makedirs(os.path.dirname(self.bootstrap_path), exist_ok=True)
        self._dump_binary(self.ranking_path, _build_ranking_archive())
        self._dump_binary(self.bootstrap_path, _build_bootstrap_archive())
        Context.clear()
        Context.set_data_folder(self.data_dir)
        Context.set_files_found([self.ranking_path, self.bootstrap_path])

    def tearDown(self):
        Context.clear()
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    @staticmethod
    def _dump_binary(path, obj):
        with open(path, "wb") as handle:
            plistlib.dump(obj, handle, fmt=plistlib.PlistFormat.FMT_BINARY)

    def test_parses_ranking_and_bootstrap_preserving_cross_file_duplicates(self):
        headers, rows, source = module.instagram_cached_users.__wrapped__(Context)

        self.assertEqual(
            headers,
            ("User ID", "Username", "Full Name", "Owner/Account ID", "Source Type", "Source File"),
        )
        ranking_rel_norm = os.path.normpath(RANKING_REL)
        bootstrap_rel_norm = os.path.normpath(BOOTSTRAP_REL)
        self.assertEqual(
            rows,
            [
                ("100000001", "shared_user", "Shared User", "90000000001", "Ranking Cache", ranking_rel_norm),
                ("987654321", "alice_cache", "", "90000000001", "Ranking Cache", ranking_rel_norm),
                ("100000001", "shared_user", "Shared User", "90000000001", "Shared Bootstrap", bootstrap_rel_norm),
                ("444444444", "bob_bootstrap", "Bob Bootstrap", "90000000001", "Shared Bootstrap", bootstrap_rel_norm),
            ],
        )
        self.assertEqual(source, f"{ranking_rel_norm}\n{bootstrap_rel_norm}")

    def test_raw_archive_fallback_reads_unreferenced_objects(self):
        self._dump_binary(self.ranking_path, _build_unreferenced_fallback_archive())
        Context.set_files_found([self.ranking_path])

        _, rows, source = module.instagram_cached_users.__wrapped__(Context)

        ranking_rel_norm = os.path.normpath(RANKING_REL)
        self.assertEqual(
            rows,
            [
                ("314159", "fallback_user", "Fallback User", "90000000001", "Ranking Cache", ranking_rel_norm),
            ],
        )
        self.assertEqual(source, ranking_rel_norm)

    def test_cyclic_uid_references_do_not_recurse_infinitely(self):
        cyclic_plist = {
            "$objects": [
                "$null",
                {
                    "pk": plistlib.UID(2),
                    "userName": plistlib.UID(3),
                    "self_ref": plistlib.UID(1),
                },
                "777",
                "cycle_safe_user",
            ],
            "$top": {"root": plistlib.UID(1)},
        }

        users = list(module._users(cyclic_plist))  # pylint: disable=protected-access
        self.assertEqual(users, [("777", "cycle_safe_user", "")])

    def test_corrupt_and_non_dict_plists_are_skipped_safely(self):
        with open(self.ranking_path, "wb") as handle:
            handle.write(b"not a valid plist")
        self._dump_binary(self.bootstrap_path, ["list", "root", "not", "dict"])

        _, rows, _ = module.instagram_cached_users.__wrapped__(Context)
        self.assertEqual(rows, [])

    def test_file_seeker_matches_declared_artifact_paths(self):
        out_data = os.path.join(self.tmpdir, "staged")
        os.makedirs(out_data, exist_ok=True)
        seeker = FileSeekerDir(self.data_dir, out_data)
        patterns = module.__artifacts_v2__["instagram_cached_users"]["paths"]

        matched = []
        for pattern in patterns:
            matched.extend(seeker.search(pattern))

        basenames = sorted(os.path.basename(p) for p in matched)
        self.assertEqual(
            basenames,
            [
                "ig-ranking-data-ig-ranking-entity-ids-to-entities-and-additional-user-info.plist",
                "shared_bootstraps.plist",
            ],
        )


if __name__ == "__main__":
    unittest.main()
