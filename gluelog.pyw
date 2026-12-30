"""複製貼上路線記錄器：只記「從哪裡複製、貼到哪裡」，不存任何內容。"""
import csv
import ctypes
import logging
import os
import re
import sys
import time
import winreg
from ctypes import wintypes as wt
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit

import report

NAME = "複製貼上路線記錄器"
BASE = Path(__file__).resolve().parent
LOG = BASE / "routes.csv"
PAGE = BASE / "report.html"
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"

BROWSERS = {
    "chrome": "Chrome", "msedge": "Edge", "firefox": "Firefox",
    "brave": "Brave", "opera": "Opera", "vivaldi": "Vivaldi",
}
APPS = {
    "code": "VS Code", "winword": "Word", "excel": "Excel", "powerpnt": "PowerPoint",
    "claude": "Claude", "chatgpt": "ChatGPT", "line": "LINE", "discord": "Discord",
    "explorer": "檔案總管", "notepad": "記事本", "mspaint": "小畫家",
    "windowsterminal": "終端機", "cmd": "終端機", "powershell": "終端機", "pwsh": "終端機",
    "snippingtool": "剪取工具", "screenclippinghost": "剪取工具",
    "phoneexperiencehost": "手機連結", "applicationframehost": "Windows 市集 App",
    "svchost": "剪貼簿歷程", "textinputhost": "剪貼簿歷程",
}
# 只認得這張表上的網站，其他一律記成「其他網頁」，瀏覽紀錄才不會跑進檔案
# 名稱, 網域, 分頁標題
SITES = [
    ("ChatGPT", "chatgpt.com", "ChatGPT"),
    ("Claude", "claude.ai", "Claude"),
    ("Gemini", "gemini.google.com", "(Google )?Gemini"),
    ("AI Studio", "aistudio.google.com", "Google AI Studio"),
    ("NotebookLM", "notebooklm.google.com", "NotebookLM"),
    ("Perplexity", "perplexity.ai", "Perplexity"),
    ("Gmail", "mail.google.com", "Gmail"),
    ("Google 文件", "docs.google.com", "Google (文件|試算表|簡報|Docs|Sheets|Slides)"),
    ("Google 雲端硬碟", "drive.google.com", "Google (雲端硬碟|Drive)"),
    ("Google 搜尋", "www.google.com", "Google (搜尋|Search)"),
    ("GitHub", "github.com", "GitHub"),
    ("Stack Overflow", "stackoverflow.com", "Stack Overflow"),
    ("YouTube", "youtube.com", "YouTube"),
    ("Discord", "discord.com", "Discord"),
    ("Notion", "notion.so", "Notion"),
    ("HackMD", "hackmd.io", "HackMD"),
    ("Canva", "canva.com", "Canva"),
    ("Figma", "figma.com", "Figma"),
    ("Facebook", "facebook.com", "Facebook"),
    ("學校網站", "edu.tw", ""),
]
TITLES = [(name, re.compile(rf"(^| [-–|·•] )({pat})( [-—|] |$)")) for name, _, pat in SITES if pat] + [
    ("GitHub", re.compile(r"^[\w.-]+/[\w.-]+: | · [\w.-]+/[\w.-]+( - |$)")),
    ("新分頁", re.compile("^(新分頁|新索引標籤|New [Tt]ab)")),
]
# 未讀數和分頁數會一直變，拿掉後同一個分頁才認得出來
NOISE = re.compile(r"^\(\d+\+?\) | 和[^-]*\d+ 個頁面| and \d+ more pages?")

WM_DESTROY, WM_INPUT, WM_LBUTTONUP, WM_RBUTTONUP = 0x02, 0xFF, 0x202, 0x205
WM_CLIPBOARDUPDATE, WM_TRAY = 0x31D, 0x8001
VK_SHIFT, VK_CTRL, VK_ALT, VK_INSERT, VK_V = 0x10, 0x11, 0x12, 0x2D, 0x56
CF_DIB, CF_UNICODETEXT, CF_HDROP = 8, 13, 15
NIM_ADD, NIM_MODIFY, NIM_DELETE = 0, 1, 2
NIF_MESSAGE, NIF_ICON, NIF_TIP, NIF_INFO = 0x1, 0x2, 0x4, 0x10
TPM_NONOTIFY, TPM_RETURNCMD, MF_CHECKED = 0x80, 0x100, 0x8
RID_INPUT, RIDEV_INPUTSINK, RI_KEY_BREAK = 0x10000003, 0x100, 1
IMAGE_ICON, LR_LOADFROMFILE, SM_CXSMICON = 1, 0x10, 49
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
ERROR_ALREADY_EXISTS = 183
MB_ICONINFORMATION = 0x40
KINDS = [(CF_HDROP, "檔案"), (CF_UNICODETEXT, "文字"), (CF_DIB, "圖片")]

LRESULT = ctypes.c_ssize_t
WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM)


class WNDCLASS(ctypes.Structure):
    _fields_ = [
        ("style", wt.UINT), ("lpfnWndProc", WNDPROC), ("cbClsExtra", ctypes.c_int),
        ("cbWndExtra", ctypes.c_int), ("hInstance", wt.HINSTANCE), ("hIcon", wt.HICON),
        ("hCursor", wt.HANDLE), ("hbrBackground", wt.HBRUSH),
        ("lpszMenuName", wt.LPCWSTR), ("lpszClassName", wt.LPCWSTR),
    ]


class NOTIFYICONDATA(ctypes.Structure):
    _fields_ = [
        ("cbSize", wt.DWORD), ("hWnd", wt.HWND), ("uID", wt.UINT), ("uFlags", wt.UINT),
        ("uCallbackMessage", wt.UINT), ("hIcon", wt.HICON), ("szTip", wt.WCHAR * 128),
        ("dwState", wt.DWORD), ("dwStateMask", wt.DWORD), ("szInfo", wt.WCHAR * 256),
        ("uVersion", wt.UINT), ("szInfoTitle", wt.WCHAR * 64), ("dwInfoFlags", wt.DWORD),
        ("guidItem", ctypes.c_byte * 16), ("hBalloonIcon", wt.HICON),
    ]


class RAWINPUTDEVICE(ctypes.Structure):
    _fields_ = [("usUsagePage", wt.USHORT), ("usUsage", wt.USHORT),
                ("dwFlags", wt.DWORD), ("hwndTarget", wt.HWND)]


class RAWINPUTHEADER(ctypes.Structure):
    _fields_ = [("dwType", wt.DWORD), ("dwSize", wt.DWORD),
                ("hDevice", wt.HANDLE), ("wParam", wt.WPARAM)]


class RAWKEYBOARD(ctypes.Structure):
    _fields_ = [("header", RAWINPUTHEADER), ("MakeCode", wt.USHORT), ("Flags", wt.USHORT),
                ("Reserved", wt.USHORT), ("VKey", wt.USHORT), ("Message", wt.UINT),
                ("ExtraInformation", wt.ULONG), ("pad", ctypes.c_byte * 8)]


user32, kernel32, shell32 = (ctypes.WinDLL(n, use_last_error=True) for n in ("user32", "kernel32", "shell32"))

# 64 位元下沒宣告型別的話，視窗代碼會被截成 32 位元
for dll, name, res, *args in [
    (user32, "DefWindowProcW", LRESULT, wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM),
    (user32, "CreateWindowExW", wt.HWND, wt.DWORD, wt.LPCWSTR, wt.LPCWSTR, wt.DWORD, *[ctypes.c_int] * 4,
     wt.HWND, wt.HMENU, wt.HINSTANCE, wt.LPVOID),
    (user32, "LoadImageW", wt.HANDLE, wt.HINSTANCE, wt.LPCWSTR, wt.UINT, ctypes.c_int, ctypes.c_int, wt.UINT),
    (user32, "GetForegroundWindow", wt.HWND),
    (user32, "SetForegroundWindow", wt.BOOL, wt.HWND),
    (user32, "GetWindowThreadProcessId", wt.DWORD, wt.HWND, ctypes.POINTER(wt.DWORD)),
    (user32, "GetWindowTextW", ctypes.c_int, wt.HWND, wt.LPWSTR, ctypes.c_int),
    (user32, "GetAsyncKeyState", ctypes.c_short, ctypes.c_int),
    (user32, "RegisterRawInputDevices", wt.BOOL, ctypes.POINTER(RAWINPUTDEVICE), wt.UINT, wt.UINT),
    (user32, "GetRawInputData", wt.UINT, wt.LPARAM, wt.UINT, wt.LPVOID, ctypes.POINTER(wt.UINT), wt.UINT),
    (user32, "AddClipboardFormatListener", wt.BOOL, wt.HWND),
    (user32, "RegisterClipboardFormatW", wt.UINT, wt.LPCWSTR),
    (user32, "OpenClipboard", wt.BOOL, wt.HWND),
    (user32, "GetClipboardOwner", wt.HWND),
    (user32, "GetClipboardData", wt.HANDLE, wt.UINT),
    (user32, "CreatePopupMenu", wt.HMENU),
    (user32, "AppendMenuW", wt.BOOL, wt.HMENU, wt.UINT, ctypes.c_size_t, wt.LPCWSTR),
    (user32, "TrackPopupMenu", ctypes.c_int, wt.HMENU, wt.UINT, *[ctypes.c_int] * 3, wt.HWND, wt.LPVOID),
    (user32, "DestroyMenu", wt.BOOL, wt.HMENU),
    (user32, "DestroyWindow", wt.BOOL, wt.HWND),
    (user32, "MessageBoxW", ctypes.c_int, wt.HWND, wt.LPCWSTR, wt.LPCWSTR, wt.UINT),
    (kernel32, "GetModuleHandleW", wt.HMODULE, wt.LPCWSTR),
    (kernel32, "CreateMutexW", wt.HANDLE, wt.LPVOID, wt.BOOL, wt.LPCWSTR),
    (kernel32, "OpenProcess", wt.HANDLE, wt.DWORD, wt.BOOL, wt.DWORD),
    (kernel32, "QueryFullProcessImageNameW", wt.BOOL, wt.HANDLE, wt.DWORD, wt.LPWSTR, ctypes.POINTER(wt.DWORD)),
    (kernel32, "CloseHandle", wt.BOOL, wt.HANDLE),
    (kernel32, "GlobalLock", wt.LPVOID, wt.HGLOBAL),
    (kernel32, "GlobalUnlock", wt.BOOL, wt.HGLOBAL),
    (kernel32, "GlobalSize", ctypes.c_size_t, wt.HGLOBAL),
    (shell32, "Shell_NotifyIconW", wt.BOOL, wt.DWORD, ctypes.POINTER(NOTIFYICONDATA)),
]:
    fn = getattr(dll, name)
    fn.restype, fn.argtypes = res, args

SOURCE_URL = user32.RegisterClipboardFormatW("Chromium internal source URL")
# 密碼管理器用這兩個標記要求別人不要記錄
SECRET = [user32.RegisterClipboardFormatW(n)
          for n in ("ExcludeClipboardContentFromMonitorProcessing", "Clipboard Viewer Ignore")]


def exe_of(hwnd):
    pid = wt.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    proc = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid.value)
    if not proc:
        return ""
    buf, size = ctypes.create_unicode_buffer(1024), wt.DWORD(1024)
    kernel32.QueryFullProcessImageNameW(proc, 0, buf, ctypes.byref(size))
    kernel32.CloseHandle(proc)
    return Path(buf.value).stem


def title_of(hwnd):
    buf = ctypes.create_unicode_buffer(512)
    user32.GetWindowTextW(hwnd, buf, 512)
    return NOISE.sub("", buf.value)


def copied_site(hwnd):
    """Chrome 系瀏覽器會把來源網址附在剪貼簿裡，用它認出是哪個網站。"""
    for _ in range(5):
        if user32.OpenClipboard(hwnd):
            break
        time.sleep(0.01)
    else:
        return ""
    try:
        handle = user32.GetClipboardData(SOURCE_URL)
        ptr = kernel32.GlobalLock(handle) if handle else None
        if not ptr:
            return ""
        url = ctypes.string_at(ptr, kernel32.GlobalSize(handle)).split(b"\0")[0].decode("utf-8", "ignore")
        kernel32.GlobalUnlock(handle)
    finally:
        user32.CloseClipboard()
    host = urlsplit(url).hostname or ""
    return next((name for name, domain, _ in SITES if host == domain or host.endswith("." + domain)), "")


def pressed(vk):
    return user32.GetAsyncKeyState(vk) < 0


def alert(text):
    user32.MessageBoxW(None, text, NAME, MB_ICONINFORMATION)


def run_key():
    return winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_READ | winreg.KEY_WRITE)


def autostart_on():
    with run_key() as key:
        try:
            winreg.QueryValueEx(key, "GlueLog")
            return True
        except FileNotFoundError:
            return False


def toggle_autostart():
    if "WindowsApps" in sys.executable:
        # 商店版 Python 改登錄檔只會改到自己的沙盒，開機時不生效
        alert("你裝的是 Microsoft Store 版 Python，沒辦法從這裡設定。\n\n"
              "改用這個方法：按 Win+R 輸入 shell:startup，把 start.bat 的捷徑放進打開的資料夾。")
        return
    on = autostart_on()
    with run_key() as key:
        if on:
            winreg.DeleteValue(key, "GlueLog")
        else:
            command = f'"{sys.executable}" "{Path(__file__).resolve()}"'
            winreg.SetValueEx(key, "GlueLog", 0, winreg.REG_SZ, command)


class App:
    def __init__(self):
        self.source = self.kind = ""
        self.sites = {}  # 分頁標題對應的網站，只放記憶體
        self.unsaved = []
        self.paused = self.held = False
        self.taskbar_created = user32.RegisterWindowMessageW("TaskbarCreated")

        self.proc = WNDPROC(self.on_message)  # 不留參考會被回收，視窗一收到訊息就閃退
        wc = WNDCLASS(lpfnWndProc=self.proc, hInstance=kernel32.GetModuleHandleW(None), lpszClassName="GlueLog")
        user32.RegisterClassW(ctypes.byref(wc))
        self.hwnd = user32.CreateWindowExW(0, "GlueLog", NAME, 0, 0, 0, 0, 0, None, None, wc.hInstance, None)
        size = user32.GetSystemMetrics(SM_CXSMICON)
        self.icon = user32.LoadImageW(None, str(BASE / "icon.ico"), IMAGE_ICON, size, size, LR_LOADFROMFILE)
        self.tray(NIM_ADD, "已在背景執行，點這個圖示可以看排行榜。")

        user32.AddClipboardFormatListener(self.hwnd)
        # 用 Raw Input 旁聽鍵盤，不掛鉤子，才不會拖慢打字和遊戲
        dev = RAWINPUTDEVICE(1, 6, RIDEV_INPUTSINK, self.hwnd)
        user32.RegisterRawInputDevices(ctypes.byref(dev), 1, ctypes.sizeof(dev))

    def tray(self, action, info=""):
        flags = NIF_MESSAGE | NIF_ICON | NIF_TIP | (NIF_INFO if info else 0)
        data = NOTIFYICONDATA(
            cbSize=ctypes.sizeof(NOTIFYICONDATA), hWnd=self.hwnd, uID=1, uFlags=flags, uCallbackMessage=WM_TRAY,
            hIcon=self.icon, szTip=NAME + ("（暫停中）" if self.paused else ""),
            szInfo=info, szInfoTitle=NAME if info else "")
        shell32.Shell_NotifyIconW(action, ctypes.byref(data))

    def on_message(self, hwnd, msg, wp, lp):
        if msg == WM_CLIPBOARDUPDATE:
            self.on_copy()
        elif msg == WM_INPUT:
            self.on_key(lp)
        elif msg == WM_TRAY and lp in (WM_LBUTTONUP, WM_RBUTTONUP):
            self.menu()
        elif msg == self.taskbar_created:  # 檔案總管重啟後圖示會消失，要重放
            self.tray(NIM_ADD)
        elif msg == WM_DESTROY:
            self.tray(NIM_DELETE)
            user32.PostQuitMessage(0)
        return user32.DefWindowProcW(hwnd, msg, wp, lp)

    def on_copy(self):
        self.source = ""
        if self.paused or any(user32.IsClipboardFormatAvailable(f) for f in SECRET):
            return
        front = user32.GetForegroundWindow()
        exe = exe_of(user32.GetClipboardOwner()) or exe_of(front)
        site = copied_site(self.hwnd) if exe.lower() in BROWSERS else ""
        if site:
            self.sites[title_of(front)] = site
        self.source = site or self.place(exe, front)
        self.kind = next((name for fmt, name in KINDS if user32.IsClipboardFormatAvailable(fmt)), "其他")

    def on_key(self, lp):
        raw, size = RAWKEYBOARD(), wt.UINT(ctypes.sizeof(RAWKEYBOARD))
        user32.GetRawInputData(lp, RID_INPUT, ctypes.byref(raw), ctypes.byref(size), ctypes.sizeof(RAWINPUTHEADER))
        if raw.VKey not in (VK_V, VK_INSERT):
            return
        down = not raw.Flags & RI_KEY_BREAK
        first, self.held = down and not self.held, down  # 按住不放會連發，只算一次
        if first and not pressed(VK_ALT) and pressed(VK_CTRL if raw.VKey == VK_V else VK_SHIFT):
            self.on_paste()

    def on_paste(self):
        if self.paused or not self.source:
            return
        front = user32.GetForegroundWindow()
        self.save([datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                   self.source, self.place(exe_of(front), front), self.kind])

    def place(self, exe, hwnd):
        name = exe.lower()
        if name not in BROWSERS:
            return APPS.get(name, exe or "未知程式")
        title = title_of(hwnd)
        return (self.sites.get(title)
                or next((site for site, pat in TITLES if pat.search(title)), None)
                or BROWSERS[name] + "（其他網頁）")

    def save(self, row):
        self.unsaved.append(row)
        new = not LOG.exists()
        try:
            with LOG.open("a", newline="", encoding="utf-8-sig" if new else "utf-8") as f:
                out = csv.writer(f)
                if new:
                    out.writerow(report.COLUMNS)
                out.writerows(self.unsaved)
            self.unsaved.clear()
        except PermissionError:
            pass  # 檔案正被 Excel 開著，留到下次貼上再補寫

    def menu(self):
        items = [("看排行榜", False, self.show), ("暫停記錄", self.paused, self.toggle_pause),
                 ("開機自動啟動", autostart_on(), toggle_autostart), ("結束", False, self.quit)]
        menu = user32.CreatePopupMenu()
        for i, (text, checked, _) in enumerate(items, 1):
            user32.AppendMenuW(menu, MF_CHECKED if checked else 0, i, text)
        pos = wt.POINT()
        user32.GetCursorPos(ctypes.byref(pos))
        user32.SetForegroundWindow(self.hwnd)  # 少了這行，點旁邊時選單不會收起來
        picked = user32.TrackPopupMenu(menu, TPM_RETURNCMD | TPM_NONOTIFY, pos.x, pos.y, 0, self.hwnd, None)
        user32.DestroyMenu(menu)
        if picked:
            items[picked - 1][2]()

    def show(self):
        report.build(LOG, PAGE)
        os.startfile(PAGE)

    def toggle_pause(self):
        self.paused, self.source = not self.paused, ""
        self.tray(NIM_MODIFY)

    def quit(self):
        user32.DestroyWindow(self.hwnd)


def main():
    # pythonw 沒有主控台，錯誤不寫檔就完全看不到
    logging.basicConfig(handlers=[logging.FileHandler(BASE / "error.log", encoding="utf-8", delay=True)],
                        format="%(asctime)s %(message)s")
    sys.excepthook = lambda *e: logging.error("主程式錯誤", exc_info=e)
    sys.unraisablehook = lambda e: logging.error(
        "事件處理錯誤", exc_info=(e.exc_type, e.exc_value, e.exc_traceback))

    lock = kernel32.CreateMutexW(None, False, "GlueLog")
    if ctypes.get_last_error() == ERROR_ALREADY_EXISTS:
        alert("已經在執行了，看一下右下角的圖示（可能收在「^」裡）。")
        return
    user32.SetProcessDPIAware()
    app = App()  # 看起來沒用到，但要留著參考，物件被回收就會閃退
    msg = wt.MSG()
    while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
        user32.TranslateMessage(ctypes.byref(msg))
        user32.DispatchMessageW(ctypes.byref(msg))
    kernel32.CloseHandle(lock)


if __name__ == "__main__":
    main()
