"""Small explicit counterexamples and independent cross-checks."""
import unittest
from math import fsum
from decisions import SocialRing, ring_kernel
from movement import Person, Corridor
from phase_prediction import verify
from .engine import (difference, experiment, forecast, orbit, pulse_pair, realize, sequential)
from .average import spectrum, run


class ValidationTests(unittest.TestCase):
    def test_kernel_and_modes(self):
        kernel=ring_kernel(24,4,.2)
        for i,row in enumerate(kernel):
            self.assertAlmostEqual(fsum(w for j,w in row),1)
            self.assertNotIn(i,[j for j,w in row])
        with self.assertRaises(ValueError):
            ring_kernel(8,4,.2)
        self.assertEqual(spectrum(0),('zero',None))
        self.assertEqual(spectrum(1.2),('unstable',None))
        _,arr=run(24,12,None,.001,4)
        self.assertTrue(all(a[1]*b[1]<0 for a,b in zip(arr,arr[1:])))

    def test_equal_mean_is_not_reunion(self):
        d=difference((1,-1,-1),(-1,1,-1))
        self.assertEqual((d['D'],d['dm'],d['plus'],d['minus']),(2,0,2,1))

    def test_ties_at_both_ends(self):
        # Old - remains - at H=0, old + remains + at H+dh=0.
        ring=SocialRing.from_values('abcd',1,.2,[0]*4,[0,0,.5,.5],[[0,0]]*4,0)
        s=(-1,1,-1,1)
        update=lambda x:ring.update(x,0.)
        base=orbit(s,update)
        a,m=pulse_pair(ring,0.,base,update,1,.5)
        self.assertEqual(m['ties'],[0,1,2,3])
        self.assertEqual(a(1),(1,1,-1,1))
        self.assertEqual(m['flipped'],[0,3])

    def test_prefix_and_rare_progress(self):
        s=[(1,1,1,-1),(-1,1,-1,1),(-1,1,-1,-1)]
        step=dict(zip(s,s[1:]+[s[-1]]))
        x=(1,3,6,8)
        pred=forecast(orbit(s[0],step.get),'abcd',x,8,1)
        ref,_=verify(Corridor(8,'absorbing'),tuple(Person(k,i) for k,i in zip('abcd',x)),
                     s[0],step.get,1,16,10)
        self.assertEqual((pred['pre'],pred['block_ids'],pred['rank']),(1,['c','a'],1))
        self.assertEqual(pred['predicted'],ref['verified_final'])
        s=[(-1,-1,-1),(1,-1,-1),(-1,1,-1),(-1,-1,1)]
        step=dict(zip(s,s[1:]+s[:1]))
        self.assertEqual(forecast(orbit(s[0],step.get),'abc',(1,2,3),5,1)['predicted'],3)

    def test_offset_replay(self):
        r=experiment(102,0.,[1,2],[],offsets=[(2,1)],full=True)
        a,b,c=r['controls'].values()
        self.assertEqual((a['final'],b['final'],c['final']),(16,0,1))
        self.assertEqual(c['events'],[(18,23)])
        self.assertEqual((b['phases'],c['phases']),([1],[0]))

    def test_reunion_keeps_the_position(self):
        ring=SocialRing.from_values('abc',1,.2,[0]*3,[-1,-1,.25],[[0,0]]*3,0)
        x=(1,3,5)
        s=(1,1,1)
        a,ac=sequential(ring,s,x,7,0.,1,frames=True)
        b,bc=sequential(ring,s,x,7,0.,1,u=1,dh=.5,frames=True)
        self.assertEqual(ac[1][2],bc[1][2])
        self.assertNotEqual(ac[0][2],bc[0][2])
        self.assertEqual((a['final'],b['final']),(0,0))
        self.assertNotEqual(ac[0][-1],bc[0][-1])

    def test_horizon_and_censor(self):
        ring,s,x,L=realize(102)
        a,_=sequential(ring,s,x,L,0.,1,limit=12,extended=12,T=10)
        self.assertEqual((a['final'],a['ET'],a['W']),(None,0,240))
        a,_=sequential(ring,s,x,L,0.,1)
        self.assertEqual(a['W'],sum(min(200,t or 200) for t in a['exit_times']))
        self.assertIsNone(a['t90'])
        self.assertEqual(a['final'],16)

    def test_early_boundary_does_not_cancel_future_pulse(self):
        ring=SocialRing.from_values('abc',1,.2,[0]*3,[.25]*3,[[0,0]]*3,0)
        a,_=sequential(ring,(-1,)*3,(1,3,5),5,0.,1,u=5,dh=.5,frames=True)
        self.assertEqual(a['events'],[(5,2)])
        self.assertEqual(a['certificate'],'joint_repeat')

    def test_clock_input_verified_against_repository(self):
        from coupled import run as original, Clock
        ring,s,x,L=realize(10173)
        initial=tuple(Person(i,j) for i,j in zip(ring.ids,x))
        log,frames=original("test",ring,Corridor(L,'absorbing'),initial,s,
                       Clock(4,90),lambda n:.35+.1 if n==4 else .35)
        data,(_,states,history,_)=sequential(ring,s,x,L,.35,4,u=4,dh=.1,frames=True)
        self.assertEqual([f.intentions for f in frames if f.phase=='movement'],states[1:])
        self.assertEqual(len(log['trials']),data['t_all'])
