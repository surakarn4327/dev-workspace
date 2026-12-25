"""Street corner with its regulars: checks that people and buildings belong to the same world."""
from shophouse import *
from people import *
from vehicles import *
z = 1.12
somsri(face(8.75, -3.0, 140, 0, z))
box(I, 1.7, 2.1, -2.7, -2.3, 0, .055, 'woodl'); stool(1.9, -2.5, 'redp', .055); nuat(face(1.9, -2.5, 140, 0, z))
win(face(3.2, -3.45, 150, 0, z))
tuktuk(at(7.6, -5.35, 90, 1.0, -.2))
render('street', (5.6, -3.0, 1.7), 12.5, 1300, 18, .7)
