"""Factory programs: (name, changes from the defaults). Choice values are written by name."""


def P(eq, a0, a1, a2, rate, cut, rez, **kw):
    d = dict(eq=eq, a0=a0, a1=a1, a2=a2, rate=rate, cut=cut, rez=rez)
    d.update(kw)
    return d


PROGRAMS = [
    ('First Groan', {}),
    # drones
    ('Cellar Choir', P('Twin Saw', 24, 80, 0, 62, 46, 55, width=65, mod=30, lfor=18, rlev=45, rdec=70)),
    ('Old Pipes', P('Hollow Organ', 180, 110, 40, 66, 58, 35, width=50, mod=18, lfow='Sine', lfor=25, rlev=40)),
    ('Slow Tide', P('Pulse Sweep', 200, 230, 90, 60, 52, 45, mod=35, lfow='Sine', lfor=8, dmix=25, rlev=45, fin=55, fout=60, width=50)),
    ('Glass Crypt', P('Fold Bell', 40, 120, 60, 72, 74, 25, rlev=60, rdec=85, dmix=20, width=75)),
    ('Two Wells', P('Two Clocks', 33, 150, 0, 56, 50, 60, mod=20, lfow='Rnd Slopes', lfor=28, rlev=50, rdec=75, width=60)),
    ('Sub Cellar', P('Twin Saw', 4, 0, 0, 60, 34, 66, mod=10, rlev=15, dmix=0, noise=4)),
    # scream
    ('Filter Howl', P('Twin Saw', 120, 40, 10, 58, 55, 96, mod=45, lfow='Triangle', lfor=20, rlev=35, width=35)),
    ('Banshee Ramp', P('Hollow Organ', 255, 40, 10, 64, 40, 92, mod=75, lfow='Ramp Up', lfor=33, dmix=35, dfbk=60, width=45)),
    ('Falling Siren', P('Pulse Sweep', 20, 40, 0, 68, 35, 94, mod=80, lfow='Ramp Down', lfor=45, dmix=30, width=35)),
    ('Wolf Vowels', P('Fold Bell', 140, 30, 0, 55, 45, 85, mod=55, lfow='Rnd Levels', lfor=55, rlev=30, width=30)),
    # patterns
    ('Night Ladder', P('Ladder', 100, 90, 120, 66, 66, 35, dsync='1/8D', dmix=40, dfbk=55, width=35)),
    ('Broken Music Box', P('Old Tune', 80, 40, 0, 64, 70, 25, dsync='1/4', dmix=35, rlev=45, rdec=65, width=55)),
    ('Tune From Below', P('Old Tune', 180, 147, 64, 54, 52, 55, mod=30, lfos='1 Bar', dsync='1/8', dmix=40, width=40)),
    ('Wire Plucks', P('Plucks', 90, 68, 70, 68, 68, 40, dsync='1/8D', dmix=45, dfbk=60, width=50)),
    ('Dripping Hall', P('Plucks', 200, 150, 0, 58, 72, 20, dsync='1/4D', dmix=40, rlev=55, rdec=80, width=75)),
    ('Heart In A Jar', P('Thump', 90, 80, 120, 64, 56, 45, mod=15, dmix=15, rlev=25)),
    ('Slow Pulse Room', P('Thump', 180, 40, 40, 56, 48, 70, rlev=55, rdec=75, dsync='1/4', dmix=30, width=65)),
    ('Cross Talk', P('Cross Beat', 70, 90, 180, 66, 70, 30, dsync='1/8', dmix=30)),
    ('Gears', P('Cross Beat', 160, 30, 250, 60, 58, 68, mod=45, lfow='Square', lfos='1/4', grit=25)),
    ('Rusty Box', P('Box Kit', 17, 68, 90, 82, 75, 20, dmix=12, rlev=15, grit=20)),
    ('Basement Drums', P('Box Kit', 201, 4, 200, 82, 60, 50, dsync='1/8D', dmix=25, rlev=20)),
    # crazy
    ('Lattice Climb', P('Lattice', 60, 130, 20, 66, 62, 55, mod=40, lfow='Ramp Up', lfos='2 Bars', dmix=35, width=35)),
    ('Crawling Weave', P('Weave', 100, 50, 200, 68, 64, 45, width=60, dmix=30, rlev=35)),
    ('Square Devil', P('Square Law', 30, 70, 160, 62, 58, 75, mod=50, lfow='Sweep', lfor=40, rlev=30)),
    ('Runaway Cart', P('Runaway', 40, 33, 100, 64, 66, 50, dmix=35, dfbk=70, grit=30)),
    ('Insect Engine', P('Runaway', 200, 90, 20, 74, 76, 30, wand=35, wrate=45, rlev=30)),
    ('Shortwave', P('Static', 200, 20, 90, 66, 60, 80, mod=60, lfow='Rnd Slopes', lfor=50, dmix=25, width=30)),
    ('Sleet', P('Static', 0, 200, 40, 90, 70, 35, noise=35, mod=20, rlev=55, width=60)),
    # ours
    ('Wandering Thing', P('Ladder', 128, 128, 128, 62, 58, 50, wand=55, wrate=35, mod=25, lfow='Sine', dmix=35, rlev=40, seed=7, width=60)),
    ('Backwards Prayer', P('Old Tune', 120, 200, 0, 62, 66, 35, rvs=100, dmix=60, dsync='1/2', dfbk=50, rlev=45, width=80)),
    ('Grit Tape', P('Pulse Sweep', 80, 180, 0, 56, 56, 45, grit=80, dmix=55, dfbk=80, dtime=55, width=30)),
    ('Frost Chamber', P('Fold Bell', 200, 60, 30, 70, 68, 40, rlev=80, rdec=100, osc=60, width=85)),
    ('Keys Of Stone', P('Twin Saw', 16, 0, 0, 67, 60, 50, ktrk='On', hold='Off', rstk='On', fin=5, fout=45, rlev=35, mod=15, width=45)),
    ('Keyed Ladder', P('Ladder', 160, 40, 90, 67, 66, 40, ktrk='On', hold='Off', rstk='On', fin=2, fout=30, dsync='1/8D', dmix=30, width=30)),
]
