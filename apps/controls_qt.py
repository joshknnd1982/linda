import sys
from PyQt6.QtWidgets import *; from PyQt6.QtCore import Qt
a = QApplication(sys.argv); w = QWidget(); w.setWindowTitle("Nameless controls"); l = QVBoxLayout(w)
c = QWidget(); c.setMinimumSize(80, 40); c.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
for x in (QPushButton("First"), QPushButton(""), QLineEdit(), c, QCheckBox(""), QComboBox(), QPushButton("Last")): l.addWidget(x)
w.show(); a.exec()
