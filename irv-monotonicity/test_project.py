"""Автоматические модульные проверки: python -m unittest test_project -v."""
from collections import Counter
from pathlib import Path
import tempfile
import unittest
from rcv_core import read_election, irv, all_lifts, lift_above, apply_moves
from search_violation import find_violation


class TestBallots(unittest.TestCase):
    def test_csv_with_commas_in_names(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'Alaska_20220816_USHouse_Special.csv'
            path.write_text('ID,Type,Group,District,Other,Precinct,Zone,Region,First,Second,Third,Fourth\n'
                            '1,5,Absentee,4,State,4,4,I,"Peltola, Mary S.","Begich, Nick",skipped,skipped\n',
                            encoding='utf-8')
            e = read_election(path)
            self.assertEqual(e.ranks, ['First', 'Second', 'Third', 'Fourth'])
            self.assertEqual(e.profiles[('Peltola, Mary S.', 'Begich, Nick')], 1)
            self.assertEqual(e.partial, 1)

    def test_skip_and_overvote(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'mock.csv'
            path.write_text('Rank 1,Rank 2,Rank 3,Rank 4\n'
                            'A,skipped,B,C\nA,skipped,skipped,C\n'
                            'B,overvote,A,C\n', encoding='utf-8')
            e = read_election(path)
            self.assertEqual(e.profiles[('A', 'B', 'C')], 1)
            self.assertEqual(e.profiles[('A',)], 1)
            self.assertEqual(e.profiles[('B',)], 1)
            self.assertEqual(e.overvotes, 1)

    def test_raise_keeps_order_of_others(self):
        before = ('B', 'C', 'A')
        for after in all_lifts(before, 'A'):
            self.assertEqual(tuple(x for x in after if x != 'A'), ('B','C'))
            self.assertLess(after.index('A'), before.index('A'))
        self.assertEqual(lift_above(before, 'A', 'C'), ('B', 'A','C'))

    def test_irv_recalculation_and_exhaustion(self):
        profile = Counter({('A', 'B', 'C'): 4, ('B','C','A'): 4, ('C','B','A'): 3})
        w, rounds = irv(profile)
        self.assertEqual(w, 'B')
        self.assertEqual(rounds[0]['eliminated'], 'C')
        self.assertEqual(sum(rounds[0]['tally'].values()), 11)

    def test_demo_violation_and_recount(self):
        profiles = Counter({('A','B','C'): 7, ('A','C','B'):3,
                            ('B','A','C'):9, ('B','C','A'):1,
                            ('C','A','B'):3, ('C','B','A'):14})
        w, before = irv(profiles)
        self.assertEqual(w, 'C')
        found = find_violation(profiles, trials=2, seed=7)
        self.assertTrue(found['found'], found)
        self.assertEqual(found['k'], 1)
        self.assertTrue(found['exact_minimum'])
        changed = apply_moves(profiles, found['moves'])
        again, after = irv(changed)
        self.assertEqual(again, 'A')
        self.assertEqual(sum(changed.values()), 37)

    def test_alaska_like_three_candidate_profile(self):
        # PROFILE IS A DIDACTIC RECONSTRUCTION, NOT THE SOURCE CSV.
        p = Counter({('Begich','Palin','Peltola'):27053,
                     ('Begich','Peltola','Palin'):15467,
                     ('Begich',):11290,
                     ('Palin','Begich','Peltola'):34049,
                     ('Palin','Peltola','Begich'):3652,
                     ('Palin',):21272,
                     ('Peltola','Begich','Palin'):47407,
                     ('Peltola','Palin','Begich'):4645,
                     ('Peltola',):23747})
        old, _ = irv(p)
        self.assertEqual(old, 'Peltola')
        found = find_violation(p, trials=1)
        self.assertTrue(found['found'])
        self.assertEqual(found['winner_after'], 'Begich')
        self.assertLess(found['k'], 6000)

    def test_first_round_majority_proves_impossibility(self):
        p = Counter({('A','B','C'):6,('B','C','A'):3,('C','B','A'):1})
        f = find_violation(p)
        self.assertFalse(f['found'])
        self.assertTrue(f['exact_minimum'])

    def test_two_candidates_proves_impossibility(self):
        p = Counter({('A','B'):4,('B','A'):3})
        f = find_violation(p)
        self.assertFalse(f['found'])
        self.assertTrue(f['exact_minimum'])

    def test_small_exact(self):
        p = Counter({('A','B','C'):3,('B','C','A'):3,('C','A','B'):3})
        f = find_violation(p, exact_limit=11)
        self.assertEqual(f['method'], 'exhaustive')
        self.assertTrue(f.get('exact_minimum') or not f['found'])


if __name__ == '__main__':
    unittest.main()
