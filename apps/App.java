import javax.swing.*; import java.awt.*;
public class App { public static void main(String[] a) { SwingUtilities.invokeLater(() -> {
  JFrame f = new JFrame("News of the day"); f.setLayout(new FlowLayout());
  f.add(new JLabel("Good morning")); f.add(new JTextField(20)); f.add(new JButton("Send it"));
  f.setDefaultCloseOperation(JFrame.EXIT_ON_CLOSE); f.pack(); f.setVisible(true); }); } }
