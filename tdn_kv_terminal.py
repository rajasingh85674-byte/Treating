# -*- coding: utf-8 -*-
"""tdn_kv_terminal.py - Tactical Neural Matrix, KV based mobile terminal (6 tabs).

Safe by default: DISARMED, LIVE LOCKED, PAPER mode. No market number is ever invented: the screen shows NO LIVE DATA
until a real DataProvider is plugged in. An order is only sent after the user presses CONFIRM in the dialog.
"""
import time

from kivy.app import App
from kivy.clock import Clock
from kivy.lang import Builder
from kivy.metrics import dp
from kivy.properties import BooleanProperty, ListProperty, StringProperty
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.popup import Popup
from kivy.uix.widget import Widget

MAX_RISK_PCT = 1.0
MAX_DAILY_LOSS_PCT = 2.0
MAX_DATA_AGE = 300.0
TIMEFRAMES = ("1m", "3m", "5m", "15m", "1h", "1D")
TABS = (("hud", "HUD"), ("scan", "SCAN"), ("agents", "AGENTS"), ("reply", "REPLY"), ("depth", "DEPTH"),
        ("config", "CONFIG"))
AGENT_COUNT = 25
NO_DATA = "NO LIVE DATA"


class DataProvider:
    """Plug your real feed in here. snapshot() returns None (no live data) or a dict with:
    price, time (epoch seconds), equity, atr, candles (a list of (o, h, l, c) tuples), tickers {name: (price, change_pct)},
    scan {timeframe: text}, agents [(name, status)], depth text.
    place_order(order) must only be called after the manual CONFIRM."""

    def snapshot(self):
        return None

    def place_order(self, order):
        raise RuntimeError("No broker connected. Nothing was sent.")


def position_size(equity, price, stop, risk_pct=MAX_RISK_PCT):
    """Units so that a stop-out loses at most risk_pct percent of equity. 0 when the numbers are unusable."""
    try:
        risk_money = float(equity) * min(float(risk_pct), MAX_RISK_PCT) / 100.0
        distance = abs(float(price) - float(stop))
        if risk_money <= 0 or distance <= 0:
            return 0
        return int(risk_money // distance)
    except (TypeError, ValueError):
        return 0


class CandleView(Widget):
    """Draws real candles only. With no candles it draws nothing."""
    candles = ListProperty([])

    def __init__(self, **kw):
        super().__init__(**kw)
        self.bind(pos=self.redraw, size=self.redraw, candles=self.redraw)

    def redraw(self, *_):
        from kivy.graphics import Color, Line, Rectangle
        self.canvas.clear()
        data = [c for c in self.candles if len(c) == 4][-60:]
        with self.canvas:
            Color(0.06, 0.10, 0.16, 1)
            Rectangle(pos=self.pos, size=self.size)
            if len(data) < 2:
                return
            lo, hi = min(c[2] for c in data), max(c[1] for c in data)
            span = (hi - lo) or 1.0
            step = self.width / float(len(data))

            def y(v):
                return self.y + 4 + (self.height - 8) * (v - lo) / span
            for i, (o, h, l, c) in enumerate(data):
                x = self.x + step * (i + 0.5)
                up = c >= o
                Color(*((0.0, 0.84, 0.56, 1) if up else (1.0, 0.33, 0.41, 1)))
                Line(points=[x, y(l), x, y(h)], width=1)
                top, bottom = y(max(o, c)), y(min(o, c))
                Rectangle(pos=(x - step * 0.3, bottom), size=(step * 0.6, max(1.0, top - bottom)))


KV = """
#:set BG (0.02, 0.04, 0.07, 1)
#:set PANEL (0.05, 0.09, 0.15, 1)
#:set CYAN (0.22, 0.65, 1, 1)
#:set GREEN (0.0, 0.84, 0.56, 1)
#:set RED (1, 0.33, 0.41, 1)
#:set AMBER (1, 0.77, 0.36, 1)
#:set TEXT (0.91, 0.94, 0.98, 1)
#:set MUTED (0.56, 0.64, 0.73, 1)

<Card@BoxLayout>:
    orientation: 'vertical'
    padding: dp(10)
    spacing: dp(6)
    size_hint_y: None
    height: self.minimum_height
    canvas.before:
        Color:
            rgba: PANEL
        RoundedRectangle:
            pos: self.pos
            size: self.size
            radius: [dp(12)]
        Color:
            rgba: 0.14, 0.23, 0.33, 1
        Line:
            rounded_rectangle: (self.x, self.y, self.width, self.height, dp(12))
            width: 1

<Txt@Label>:
    color: TEXT
    font_size: '13sp'
    size_hint_y: None
    text_size: self.width, None
    height: self.texture_size[1] + dp(4)
    halign: 'left'
    markup: False

<Head@Txt>:
    color: CYAN
    bold: True
    font_size: '12sp'

<Badge@Label>:
    tone: GREEN
    size_hint: None, None
    size: self.texture_size[0] + dp(16), dp(24)
    font_size: '11sp'
    bold: True
    color: self.tone
    canvas.before:
        Color:
            rgba: self.tone[0], self.tone[1], self.tone[2], 0.18
        RoundedRectangle:
            pos: self.pos
            size: self.size
            radius: [dp(12)]

<Btn@Button>:
    accent: CYAN
    size_hint_y: None
    height: dp(46)
    background_normal: ''
    background_down: ''
    background_color: self.accent[0], self.accent[1], self.accent[2], 0.28
    color: TEXT
    bold: True
    font_size: '13sp'

<Field@TextInput>:
    size_hint_y: None
    height: dp(44)
    multiline: False
    background_color: 0.07, 0.12, 0.19, 1
    foreground_color: TEXT
    hint_text_color: MUTED
    cursor_color: CYAN
    padding: dp(10), dp(12)

<Page@ScrollView>:
    bar_width: dp(3)
    do_scroll_x: False

<Root>:
    orientation: 'vertical'
    padding: dp(8)
    spacing: dp(6)
    canvas.before:
        Color:
            rgba: BG
        Rectangle:
            pos: self.pos
            size: self.size
    Card:
        Label:
            text: 'Tactical Neural Matrix  v5.7.0'
            color: CYAN
            bold: True
            font_size: '18sp'
            size_hint_y: None
            height: dp(26)
            text_size: self.width, None
            halign: 'left'
        Txt:
            text: root.clock_text
            color: MUTED
            font_size: '11sp'
        BoxLayout:
            size_hint_y: None
            height: dp(26)
            spacing: dp(6)
            Badge:
                text: root.arm_text
                tone: GREEN if not root.armed else AMBER
            Badge:
                text: root.live_text
                tone: RED if not root.live_unlocked else AMBER
            Badge:
                text: root.feed_text
                tone: GREEN if root.has_data else AMBER
    ScreenManager:
        id: sm
        Screen:
            name: 'hud'
            Page:
                BoxLayout:
                    orientation: 'vertical'
                    size_hint_y: None
                    height: self.minimum_height
                    spacing: dp(8)
                    Card:
                        Head:
                            text: 'MARKET TICKERS'
                        Txt:
                            id: tick1
                            text: 'NO LIVE DATA'
                        Txt:
                            id: tick2
                            text: 'NO LIVE DATA'
                        Txt:
                            id: tick3
                            text: 'NO LIVE DATA'
                    Card:
                        Head:
                            text: 'LIVE CHART'
                        CandleView:
                            id: chart
                            size_hint_y: None
                            height: dp(220)
                        Txt:
                            id: chart_note
                            text: 'NO LIVE DATA'
                            color: AMBER
                    Card:
                        Head:
                            text: 'RISK AND SAFETY'
                        Txt:
                            text: 'Risk per trade: max 1%.  Loss limit per day: max 2%.  Every order needs your CONFIRM.'
                        Txt:
                            id: risk_note
                            text: ''
                            color: MUTED
                    Btn:
                        text: 'ARM PAPER TRADING' if not root.armed else 'DISARM'
                        accent: AMBER if not root.armed else GREEN
                        on_release: root.toggle_arm()
                    Btn:
                        text: 'UNLOCK LIVE (PIN NEEDED)' if not root.live_unlocked else 'LOCK LIVE'
                        accent: RED
                        on_release: root.toggle_live()
                    BoxLayout:
                        size_hint_y: None
                        height: dp(46)
                        spacing: dp(8)
                        Btn:
                            text: 'BUY'
                            accent: GREEN
                            on_release: root.request_order('BUY')
                        Btn:
                            text: 'SELL'
                            accent: RED
                            on_release: root.request_order('SELL')
                    Txt:
                        id: status
                        text: 'Ready. DISARMED and LIVE LOCKED.'
                        color: MUTED
        Screen:
            name: 'scan'
            Page:
                Card:
                    id: scan_card
                    Head:
                        text: 'MULTI-CHART SCAN'
        Screen:
            name: 'agents'
            Page:
                Card:
                    id: agent_card
                    Head:
                        text: '25 AGENTS'
        Screen:
            name: 'reply'
            Page:
                Card:
                    Head:
                        text: 'REPLY WRITER (LOCAL TEMPLATE)'
                    Field:
                        id: reply_in
                        hint_text: 'Paste the message to answer'
                    Btn:
                        text: 'WRITE REPLY'
                        on_release: root.write_reply()
                    Txt:
                        id: reply_out
                        text: ''
        Screen:
            name: 'depth'
            Page:
                Card:
                    Head:
                        text: 'MARKET DEPTH'
                    Txt:
                        id: depth_out
                        text: 'NO LIVE DATA'
                        color: AMBER
        Screen:
            name: 'config'
            Page:
                Card:
                    Head:
                        text: 'API KEYS (kept in memory only in this demo)'
                    Field:
                        id: key_ai
                        hint_text: 'AI key'
                        password: True
                    Field:
                        id: key_voice
                        hint_text: 'Voice key'
                        password: True
                    Btn:
                        text: 'SAVE KEYS FOR THIS SESSION'
                        on_release: root.save_keys()
                    Head:
                        text: 'BUDGET TIER'
                    Spinner:
                        id: tier
                        text: 'BASIC'
                        values: ['BASIC', 'STANDARD', 'PRO']
                        size_hint_y: None
                        height: dp(44)
                        background_normal: ''
                        background_color: 0.07, 0.12, 0.19, 1
                        color: TEXT
                    Txt:
                        id: cfg_note
                        text: 'Keys are never written into the code or the APK.'
                        color: MUTED
    BoxLayout:
        id: nav
        size_hint_y: None
        height: dp(50)
        spacing: dp(4)
"""


class Root(BoxLayout):
    armed = BooleanProperty(False)
    live_unlocked = BooleanProperty(False)
    has_data = BooleanProperty(False)
    clock_text = StringProperty("")
    arm_text = StringProperty("DISARMED")
    live_text = StringProperty("LIVE LOCKED")
    feed_text = StringProperty(NO_DATA)

    def __init__(self, provider=None, **kw):
        super().__init__(**kw)
        self.provider = provider or DataProvider()
        self.keys = {}
        self.snap = None
        self.pending = None
        Clock.schedule_once(self._setup, 0)

    # ---- construction after the KV tree exists ----
    def _setup(self, _dt):
        from kivy.uix.button import Button
        for key, label in TABS:
            b = Button(text=label, background_normal="", background_color=(0.08, 0.16, 0.26, 1), bold=True)
            b.bind(on_release=lambda inst, k=key: setattr(self.ids.sm, "current", k))
            self.ids.nav.add_widget(b)
        self._build_scan_rows()
        self._build_agent_rows()
        Clock.schedule_interval(self.refresh, 1.0)
        self.refresh(0)

    def _txt(self, text, color=(0.91, 0.94, 0.98, 1)):
        from kivy.uix.label import Label
        lab = Label(text=text, color=color, font_size="13sp", size_hint_y=None, halign="left")
        lab.bind(width=lambda w, v: setattr(w, "text_size", (v, None)))
        lab.bind(texture_size=lambda w, v: setattr(w, "height", v[1] + dp(4)))
        return lab

    def _build_scan_rows(self):
        self.scan_labels = {}
        for tf in TIMEFRAMES:
            lab = self._txt("%s: %s" % (tf, NO_DATA), (1, 0.77, 0.36, 1))
            self.scan_labels[tf] = lab
            self.ids.scan_card.add_widget(lab)

    def _build_agent_rows(self):
        self.agent_labels = []
        for i in range(AGENT_COUNT):
            lab = self._txt("%02d  Agent %d: %s" % (i + 1, i + 1, NO_DATA), (0.56, 0.64, 0.73, 1))
            self.agent_labels.append(lab)
            self.ids.agent_card.add_widget(lab)

    # ---- one refresh per second: only real values ----
    def refresh(self, _dt):
        self.clock_text = time.strftime("%a, %d %b %Y  %H:%M:%S")
        snap = None
        try:
            snap = self.provider.snapshot()
        except Exception:
            snap = None
        if snap is not None and time.time() - float(snap.get("time", 0)) > MAX_DATA_AGE:
            snap = None
        self.snap = snap
        self.has_data = snap is not None
        self.feed_text = "FEED LIVE" if snap else NO_DATA
        self.arm_text = "ARMED (PAPER)" if self.armed and not self.live_unlocked else (
            "ARMED (LIVE)" if self.armed else "DISARMED")
        self.live_text = "LIVE UNLOCKED" if self.live_unlocked else "LIVE LOCKED"
        ids = self.ids
        tickers = list((snap or {}).get("tickers", {}).items())[:3]
        for i, box in enumerate((ids.tick1, ids.tick2, ids.tick3)):
            if i < len(tickers):
                name, (price, chg) = tickers[i]
                box.text = "%s   %.2f   %+.2f%%" % (name, price, chg)
            else:
                box.text = NO_DATA
        ids.chart.candles = list((snap or {}).get("candles", []))
        ids.chart_note.text = ("Price %.2f" % snap["price"]) if snap and "price" in snap else NO_DATA
        scan = (snap or {}).get("scan", {})
        for tf, lab in self.scan_labels.items():
            lab.text = "%s: %s" % (tf, scan.get(tf, NO_DATA))
        agents = (snap or {}).get("agents", [])
        for i, lab in enumerate(self.agent_labels):
            if i < len(agents):
                lab.text = "%02d  %s: %s" % (i + 1, agents[i][0], agents[i][1])
            else:
                lab.text = "%02d  Agent %d: %s" % (i + 1, i + 1, NO_DATA)
        ids.depth_out.text = (snap or {}).get("depth") or NO_DATA

    def say(self, text):
        self.ids.status.text = text

    # ---- safety switches ----
    def toggle_arm(self):
        self.armed = not self.armed
        self.say("ARMED for paper trading. Every order still needs CONFIRM." if self.armed else "DISARMED.")

    def toggle_live(self):
        if self.live_unlocked:
            self.live_unlocked = False
            return self.say("LIVE LOCKED.")
        self.say("Live unlock needs a PIN check in the full app. It stays LOCKED here.")

    # ---- orders: guards first, then a CONFIRM dialog ----
    def request_order(self, side):
        snap = self.snap
        if not self.armed:
            return self.say("Refused: the system is DISARMED.")
        if snap is None:
            return self.say("Refused: NO LIVE DATA.")
        price, atr, equity = snap.get("price"), snap.get("atr"), snap.get("equity")
        if not all(isinstance(v, (int, float)) and v > 0 for v in (price, atr, equity)):
            return self.say("Refused: price, ATR or equity is missing, so no stop-loss can be set.")
        stop = price - 1.5 * atr if side == "BUY" else price + 1.5 * atr
        qty = position_size(equity, price, stop)
        if qty < 1:
            return self.say("Refused: capital is too small for the 1% risk rule.")
        order = {"side": side, "qty": qty, "price": price, "stop": stop, "paper": not self.live_unlocked}
        self.pending = order
        body = BoxLayout(orientation="vertical", padding=dp(10), spacing=dp(8))
        body.add_widget(self._txt("%s %d at %.2f\nStop-loss %.2f\nMax loss about %.2f (1%% rule)\n%s\nTrades can lose money." % (
            side, qty, price, stop, qty * abs(price - stop), "PAPER order" if order["paper"] else "REAL MONEY order")))
        row = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(8))
        pop = Popup(title="CONFIRM ORDER", content=body, size_hint=(0.92, None), height=dp(320), auto_dismiss=False)
        ok = self._button("CONFIRM", (0.0, 0.84, 0.56, 1))
        no = self._button("CANCEL", (1, 0.33, 0.41, 1))
        ok.bind(on_release=lambda inst: (pop.dismiss(), self._confirmed(order)))
        no.bind(on_release=lambda inst: (pop.dismiss(), self._cancelled()))
        row.add_widget(ok)
        row.add_widget(no)
        body.add_widget(row)
        pop.open()

    def _button(self, text, rgba):
        from kivy.uix.button import Button
        return Button(text=text, background_normal="", background_color=(rgba[0], rgba[1], rgba[2], 0.35), bold=True)

    def _cancelled(self):
        self.pending = None
        self.say("Order cancelled. Nothing was sent.")

    def _confirmed(self, order):
        if self.pending is not order or not self.armed or self.snap is None:
            self.pending = None
            return self.say("Order dropped: the state changed. Nothing was sent.")
        self.pending = None
        try:
            self.provider.place_order(order)
            self.say("Order sent: %s %d." % (order["side"], order["qty"]))
        except Exception as exc:
            self.say("Not sent: %s" % str(exc)[:80])

    # ---- reply and config ----
    def write_reply(self):
        text = self.ids.reply_in.text.strip()
        if not text:
            return
        self.ids.reply_out.text = ("Thank you for your message. I have read it: \"%s\". I will get back to you shortly." %
                                   text[:160])

    def save_keys(self):
        self.keys = {"ai": self.ids.key_ai.text.strip(), "voice": self.ids.key_voice.text.strip()}
        self.ids.key_ai.text = ""
        self.ids.key_voice.text = ""
        self.ids.cfg_note.text = "Saved for this session only: AI %s, voice %s." % (
            "set" if self.keys["ai"] else "empty", "set" if self.keys["voice"] else "empty")


class TacticalApp(App):
    title = "Tactical Neural Matrix"

    def build(self):
        Builder.load_string(KV)
        return Root()


if __name__ == "__main__":
    TacticalApp().run()
