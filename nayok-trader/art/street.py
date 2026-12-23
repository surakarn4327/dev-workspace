"""Street corner with its regulars: checks that people and buildings belong to the same world."""
from shophouse import *
from people import *
z = 1.12
somsri(face(8.75, -3.0, 140, 0, z))
stool(1.9, -2.5); nuat(face(1.9, -2.5, 140, 0, 1.0))
win(face(3.2, -3.45, 150, 0, z))
render('street', (5.6, -2.6, 1.9), 13, 1300, 20, .66)
