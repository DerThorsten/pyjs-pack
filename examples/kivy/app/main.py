"""Hello from Kivy, in the browser. It prints the input it gets
(tests/test_kivy.py checks that).

    pixi run build
"""
from kivy.app import App
from kivy.lang import Builder

KV = """
BoxLayout:
    orientation: 'vertical'
    padding: 20
    spacing: 10
    Image:
        source: 'data/logo/kivy-icon-256.png'
    Label:
        id: label
        text: 'Hello from Kivy'
        font_size: '24sp'
        size_hint_y: None
        height: self.texture_size[1]
    TextInput:
        hint_text: 'type here'
        multiline: False
        size_hint_y: None
        height: '40dp'
        on_text:
            label.text = self.text or 'Hello from Kivy'
            print('text:', self.text)
    Button:
        text: 'Clicked %d times' % self.clicks
        clicks: 0
        size_hint_y: None
        height: '48dp'
        on_release:
            self.clicks += 1
            print('clicks:', self.clicks)
"""


class HelloApp(App):
    def build(self):
        return Builder.load_string(KV)


if __name__ == "__main__":
    HelloApp().run()
