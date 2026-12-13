import unittest
from scoring import score_rows, INDIVIDUAL
from assignments import TASKS
from collections import Counter
class Tests(unittest.TestCase):
 def test_categories(self):
  rows=[dict(id=c*17+i,person=i,category=c,batch=None) for c in range(3) for i in range(17)]
  p,t=score_rows(rows)
  for c in range(3): self.assertEqual(tuple(p[c*17+i] for i in range(17)),INDIVIDUAL)
  self.assertEqual(t[0],60);self.assertEqual(t[16],30)
 def test_bonus(self):
  rows=[]
  for team,size in enumerate([4,5,4,4]):
   for _ in range(size): rows.append(dict(id=len(rows),person=len(rows),category=3,batch=str(team)))
  p,t=score_rows(rows)
  self.assertEqual(list(p.values()),[16]*4+[14]*5+[12]*4+[10]*4)
 def test_recalculation(self):
  rows=[dict(id=i,person=i,category=0,batch=None) for i in range(3)]
  self.assertEqual(score_rows(rows[1:])[0],{1:20,2:19})
  self.assertEqual(score_rows(rows)[0],{0:20,1:19,2:18})
 def test_assignments(self):
  self.assertEqual(len(TASKS),17)
  self.assertEqual(sorted(Counter(x[2] for x in TASKS.values()).values()),[4,4,4,5])
if __name__=='__main__': unittest.main()
