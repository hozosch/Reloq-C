"""Check the real SAPI settings dialog's keyboard and visual control order."""
import argparse
import ctypes
from ctypes import wintypes
import os
from pathlib import Path
import threading
import time


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--directory', type=Path, required=True)
    directory = parser.parse_args().directory.resolve()
    user32 = ctypes.WinDLL('user32', use_last_error=True)
    callback = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    user32.EnumWindows.argtypes = (callback, wintypes.LPARAM)
    user32.GetWindowThreadProcessId.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.DWORD))
    user32.GetDlgItem.argtypes = (wintypes.HWND, ctypes.c_int)
    user32.GetDlgItem.restype = wintypes.HWND
    user32.GetNextDlgTabItem.argtypes = (wintypes.HWND, wintypes.HWND, wintypes.BOOL)
    user32.GetNextDlgTabItem.restype = wintypes.HWND
    user32.GetNextDlgGroupItem.argtypes = (wintypes.HWND, wintypes.HWND, wintypes.BOOL)
    user32.GetNextDlgGroupItem.restype = wintypes.HWND
    user32.GetWindowRect.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.RECT))
    user32.GetWindowRect.restype = wintypes.BOOL
    user32.PostMessageW.argtypes = (wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
    user32.SendMessageW.argtypes = (wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
    user32.SendMessageW.restype = ctypes.c_ssize_t
    user32.IsWindowEnabled.argtypes = (wintypes.HWND,)
    user32.IsWindowEnabled.restype = wintypes.BOOL
    user32.IsWindow.argtypes = (wintypes.HWND,)
    user32.IsWindow.restype = wintypes.BOOL
    user32.SetDlgItemInt.argtypes = (wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.BOOL)
    user32.GetDlgItemInt.argtypes = (wintypes.HWND, ctypes.c_int, ctypes.POINTER(wintypes.BOOL), wintypes.BOOL)
    user32.GetDlgItemInt.restype = wintypes.UINT
    user32.GetDlgItemTextW.argtypes = (wintypes.HWND, ctypes.c_int, wintypes.LPWSTR, ctypes.c_int)
    user32.GetDlgItemTextW.restype = wintypes.UINT

    # The IDs identify real controls created by dialog.c; do not use translated
    # text to locate them, since the dialog follows the Windows UI language.
    rate_id, pauses_id, mellow_id = 103, 104, 123
    clock_id = 154
    segmentation_id, camel_id = 156, 157
    reduced_pitch_id, ssml_id = 158, 159
    overrides_id, own_rate_id, own_rate_value_id, own_pitch_id, own_volume_id, own_volume_value_id = range(126, 132)
    (rate_eci_id, rate_wpm_id, rate_wpm_value_id, pitch_eci_id,
     pitch_hz_id, pitch_value_id, pitch_hz_value_id) = range(132, 139)
    main_value_id, main_hz_id, main_label_id, main_group_id = 105, 124, 139, 140
    bm_getcheck, bm_click, wm_close = 0xF0, 0xF5, 0x10
    # Create the real settings dialog in this process. Win32 intentionally
    # does not expose edit-control text reliably across process boundaries.
    module = ctypes.WinDLL(str(directory / 'ReLoqSapi.dll'), use_last_error=True)
    show_settings = module.ReLoqSettings
    show_settings.argtypes = (wintypes.HWND, ctypes.c_int)
    show_settings.restype = ctypes.c_long
    result = []
    thread = threading.Thread(target=lambda: result.append(show_settings(None, -1)), daemon=True)
    thread.start()
    own_pid = os.getpid()
    window = None
    modal = None
    saved = None
    saved_main = None
    saved_clock = None
    saved_segmentation = saved_camel = None
    saved_reduced_pitch = None

    def find_modal():
        candidates = []

        @callback
        def visit(handle, unused):
            pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(handle, ctypes.byref(pid))
            if pid.value == own_pid and user32.GetDlgItem(handle, 1):
                # WM_INITDIALOG creates the controls before populating their
                # numbers. Wait for all values, not merely the first button.
                ready = True
                for control_id in (own_rate_value_id, rate_wpm_value_id, pitch_value_id,
                                   pitch_hz_value_id, own_volume_value_id):
                    translated = wintypes.BOOL()
                    user32.GetDlgItemInt(handle, control_id, ctypes.byref(translated), False)
                    ready = ready and bool(translated.value)
                if ready:
                    candidates.append(handle)
            return True

        user32.EnumWindows(visit, 0)
        return candidates[0] if candidates else None

    def open_modal():
        button = user32.GetDlgItem(window, overrides_id)
        assert button, 'Application overrides button not found'
        user32.PostMessageW(button, bm_click, 0, 0)
        end = time.monotonic() + 10
        while time.monotonic() < end:
            found = find_modal()
            if found:
                return found
            if not thread.is_alive():
                raise AssertionError(f'Settings dialog exited with {result}')
            time.sleep(.05)
        state = []

        @callback
        def inspect(handle, unused):
            pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(handle, ctypes.byref(pid))
            if pid.value == own_pid and user32.GetDlgItem(handle, own_rate_id):
                for control_id in (1, own_rate_value_id, rate_wpm_value_id, pitch_value_id,
                                   pitch_hz_value_id, own_volume_value_id):
                    value = ctypes.create_unicode_buffer(128)
                    user32.GetDlgItemTextW(handle, control_id, value, len(value))
                    state.append((control_id, bool(user32.GetDlgItem(handle, control_id)), value.value))
            return True

        user32.EnumWindows(inspect, 0)
        raise AssertionError(f'Application overrides dialog did not initialize: {state}')

    def close_modal(handle):
        user32.PostMessageW(handle, wm_close, 0, 0)
        end = time.monotonic() + 10
        while time.monotonic() < end:
            if not user32.IsWindow(handle) and user32.IsWindowEnabled(window):
                return
            time.sleep(.05)
        raise AssertionError('Application overrides dialog did not close')

    def checked(handle, control_id):
        return user32.SendMessageW(user32.GetDlgItem(handle, control_id), bm_getcheck, 0, 0) == 1

    def set_checked(handle, control_id, enabled):
        if checked(handle, control_id) != enabled:
            user32.SendMessageW(user32.GetDlgItem(handle, control_id), bm_click, 0, 0)
        assert checked(handle, control_id) == enabled

    def number(handle, control_id):
        translated = wintypes.BOOL()
        value = user32.GetDlgItemInt(handle, control_id, ctypes.byref(translated), False)
        assert translated.value
        return value

    def select_radio(handle, selected, other):
        user32.SendMessageW(user32.GetDlgItem(handle, selected), bm_click, 0, 0)
        assert checked(handle, selected) and not checked(handle, other)

    def text(handle, control_id):
        value = ctypes.create_unicode_buffer(256)
        user32.GetDlgItemTextW(handle, control_id, value, len(value))
        return value.value

    def select_radio_by_arrow(handle, start, target, key):
        source, destination = (user32.GetDlgItem(handle, value) for value in (start, target))
        assert user32.GetNextDlgGroupItem(handle, source, key == 0x26) == destination
        # Give the radio focus on the dialog's UI thread, then send the same
        # arrow-key messages that the dialog manager receives from a keyboard.
        user32.SendMessageW(handle, 0x28, source, 1)  # WM_NEXTDLGCTL, explicit HWND
        user32.PostMessageW(source, 0x100, key, 0)  # WM_KEYDOWN
        user32.PostMessageW(source, 0x101, key, 0)  # WM_KEYUP
        end = time.monotonic() + 3
        while time.monotonic() < end:
            if checked(handle, target) and not checked(handle, start):
                return
            time.sleep(.02)
        raise AssertionError(f'Arrow key did not select radio {target} from {start}')
    try:
        end = time.monotonic() + 20
        while time.monotonic() < end and window is None:
            candidates = []

            @callback
            def visit(handle, unused):
                pid = wintypes.DWORD()
                user32.GetWindowThreadProcessId(handle, ctypes.byref(pid))
                if (pid.value == own_pid and user32.GetDlgItem(handle, rate_id)
                        and user32.GetDlgItem(handle, mellow_id) and user32.GetDlgItem(handle, 1)):
                    pitch_ready = wintypes.BOOL()
                    user32.GetDlgItemInt(handle, main_value_id, ctypes.byref(pitch_ready), False)
                    if pitch_ready.value and user32.GetDlgItem(handle, main_hz_id):
                        candidates.append(handle)
                return True

            user32.EnumWindows(visit, 0)
            if candidates:
                window = candidates[0]
                break
            if not thread.is_alive():
                raise AssertionError(f'Settings dialog exited with {result}')
            time.sleep(.1)
        assert window, 'Settings dialog did not appear'
        tags, segmentation, prediction, camel = (user32.GetDlgItem(window, control)
                                                  for control in (110, segmentation_id, 112, camel_id))
        assert tags and segmentation and prediction and camel
        assert text(window, segmentation_id) and text(window, camel_id)
        decline = user32.GetDlgItem(window, reduced_pitch_id)
        assert decline, 'Pitch decline slider not found'
        tbm_getpos, tbm_setpos, wm_hscroll = 0x400, 0x405, 0x114
        saved_reduced_pitch = user32.SendMessageW(decline, tbm_getpos, 0, 0)
        user32.SendMessageW(decline, tbm_setpos, 1, 4)
        user32.SendMessageW(window, wm_hscroll, 0, decline)
        assert user32.SendMessageW(decline, tbm_getpos, 0, 0) == 4
        user32.SendMessageW(decline, tbm_setpos, 1, saved_reduced_pitch)
        user32.SendMessageW(window, wm_hscroll, 0, decline)
        ssml = user32.GetDlgItem(window, ssml_id)
        assert ssml and text(window, ssml_id)
        assert user32.GetNextDlgTabItem(window, tags, False) == ssml
        assert user32.GetNextDlgTabItem(window, ssml, False) == segmentation
        assert user32.GetNextDlgTabItem(window, ssml, True) == tags
        tags_rect, ssml_rect = wintypes.RECT(), wintypes.RECT()
        assert user32.GetWindowRect(tags, ctypes.byref(tags_rect))
        assert user32.GetWindowRect(ssml, ctypes.byref(ssml_rect))
        assert tags_rect.bottom <= ssml_rect.top
        previous = checked(window, ssml_id)
        process_eci = checked(window, 110)
        try:
            set_checked(window, ssml_id, not previous)
            assert checked(window, ssml_id) != previous
            assert checked(window, 110) == process_eci
        finally:
            set_checked(window, ssml_id, previous)
        assert user32.GetNextDlgTabItem(window, segmentation, False) == prediction
        assert user32.GetNextDlgTabItem(window, prediction, False) == camel
        prediction_rect, camel_rect = wintypes.RECT(), wintypes.RECT()
        assert user32.GetWindowRect(prediction, ctypes.byref(prediction_rect))
        assert user32.GetWindowRect(camel, ctypes.byref(camel_rect))
        assert prediction_rect.right <= camel_rect.left
        saved_segmentation, saved_camel = checked(window, segmentation_id), checked(window, camel_id)
        set_checked(window, segmentation_id, not saved_segmentation)
        set_checked(window, camel_id, not saved_camel)
        assert user32.GetDlgItem(window, clock_id) and text(window, clock_id), 'Original timing checkbox missing'
        saved_clock = checked(window, clock_id)
        set_checked(window, clock_id, not saved_clock)
        assert checked(window, clock_id) != saved_clock, 'Original timing checkbox did not change'
        set_checked(window, clock_id, saved_clock)
        rate, mellow, pauses = (user32.GetDlgItem(window, control)
                                for control in (rate_id, mellow_id, pauses_id))
        assert rate and mellow and pauses, 'Expected controls not found'
        assert user32.GetNextDlgTabItem(window, rate, False) == mellow
        assert user32.GetNextDlgTabItem(window, mellow, False) == pauses
        breath, boost, clock = (user32.GetDlgItem(window, control) for control in (109, 114, clock_id))
        override = user32.GetDlgItem(window, overrides_id)
        assert user32.GetNextDlgTabItem(window, breath, False) == override
        if user32.IsWindowEnabled(boost):
            assert user32.GetNextDlgTabItem(window, override, False) == boost
            assert user32.GetNextDlgTabItem(window, boost, False) == clock
        else:
            assert user32.GetNextDlgTabItem(window, override, False) == clock
        assert user32.GetNextDlgTabItem(window, clock, False) == rate
        actions = [user32.GetDlgItem(window, control) for control in (141, 153)]
        assert all(actions)
        mode, threshold = (user32.GetDlgItem(window, control) for control in (162, 163))
        assert mode and threshold and user32.GetNextDlgTabItem(window, pauses, False) == mode
        assert user32.SendMessageW(mode, 0x146, 0, 0) == 3  # CB_GETCOUNT
        assert user32.SendMessageW(threshold, 0x146, 0, 0) == 20
        original = user32.SendMessageW(mode, 0x147, 0, 0)
        for option in (1, 2, original):
            user32.SendMessageW(mode, 0x14e, option, 0)
            user32.SendMessageW(window, 0x111, 162 | (1 << 16), mode)
            following = user32.GetNextDlgTabItem(window, mode, False)
            assert following == (threshold if option == 1 else actions[0])
        assert user32.GetNextDlgTabItem(window, actions[0], False) == actions[1]
        assert user32.GetNextDlgTabItem(window, actions[1], False) == tags
        speed_rectangles = [wintypes.RECT() for _ in range(3)]
        for control, rect in zip((override, boost, clock), speed_rectangles):
            assert user32.GetWindowRect(control, ctypes.byref(rect))
        assert speed_rectangles[0].bottom <= speed_rectangles[1].top
        assert speed_rectangles[1].bottom <= speed_rectangles[2].top
        # Abbreviations, community dictionary and its source, personal files,
        # updates and folder are one uninterrupted keyboard group.
        dictionary_ids = (111, 113, 120, 155, 121, 115, 116)
        dictionary = [user32.GetDlgItem(window, control) for control in dictionary_ids]
        assert all(dictionary) and all(text(window, control) for control in (111, 113, 155, 121, 116))
        decline = user32.GetDlgItem(window, reduced_pitch_id)
        assert user32.GetNextDlgTabItem(window, user32.GetDlgItem(window, 122), False) == decline
        repeat_ids = (160, 161)
        previous = decline
        for control in repeat_ids:
            box = user32.GetDlgItem(window, control)
            assert box and text(window, control)
            assert user32.GetNextDlgTabItem(window, previous, False) == box
            initial = checked(window, control)
            try:
                set_checked(window, control, not initial)
                assert checked(window, control) != initial
            finally:
                set_checked(window, control, initial)
            previous = box
        assert user32.GetNextDlgTabItem(window, previous, False) == dictionary[0]
        for first, second in zip(dictionary, dictionary[1:]):
            assert user32.GetNextDlgTabItem(window, first, False) == second
        dictionary_rects = [wintypes.RECT() for _ in dictionary[:3]]
        for control, rect in zip(dictionary[:3], dictionary_rects):
            assert user32.GetWindowRect(control, ctypes.byref(rect))
        assert dictionary_rects[0].bottom <= dictionary_rects[1].top
        assert dictionary_rects[1].bottom <= dictionary_rects[2].top
        rectangles = [wintypes.RECT() for _ in range(3)]
        for control, rect in zip((rate, mellow, pauses), rectangles):
            assert user32.GetWindowRect(control, ctypes.byref(rect))
        assert rectangles[0].bottom <= rectangles[1].top
        assert rectangles[1].bottom <= rectangles[2].top
        mode, value = (user32.GetDlgItem(window, control) for control in (main_hz_id, main_value_id))
        assert mode and value and user32.GetDlgItem(window, main_label_id) and user32.GetDlgItem(window, main_group_id)
        assert not user32.GetDlgItem(window, 125), 'A second base-pitch edit must not be created'
        assert user32.GetNextDlgTabItem(window, mode, False) == value
        assert user32.IsWindowEnabled(value) and text(window, main_group_id)
        initial_hz = checked(window, main_hz_id)
        initial_value = number(window, main_value_id)
        set_checked(window, main_hz_id, not initial_hz)
        other_value = number(window, main_value_id)
        saved_main = ((other_value, initial_value) if initial_hz else (initial_value, other_value)) + (initial_hz,)
        set_checked(window, main_hz_id, False)
        assert user32.GetDlgItem(window, main_value_id) == value and user32.IsWindowEnabled(value)
        assert '100' in text(window, main_label_id)
        assert user32.SetDlgItemInt(window, main_value_id, 72, False)
        set_checked(window, main_hz_id, True)
        assert user32.GetDlgItem(window, main_value_id) == value and user32.IsWindowEnabled(value)
        assert '24000' in text(window, main_label_id)
        assert user32.SetDlgItemInt(window, main_value_id, 151, False)
        set_checked(window, main_hz_id, False)
        assert number(window, main_value_id) == 72
        set_checked(window, main_hz_id, True)
        assert number(window, main_value_id) == 151
        set_checked(window, main_hz_id, initial_hz)
        modal = open_modal()
        assert number(modal, pitch_value_id) == 72
        assert number(modal, pitch_hz_value_id) == 151
        controls = [own_rate_id, own_pitch_id, own_volume_id]
        edits = (own_rate_value_id, rate_wpm_value_id, pitch_value_id, pitch_hz_value_id, own_volume_value_id)
        saved = ([checked(modal, control) for control in controls],
                 [number(modal, control) for control in edits],
                 checked(modal, rate_wpm_id), checked(modal, pitch_hz_id))
        for control in controls:
            set_checked(modal, control, True)
        assert all(user32.GetDlgItem(modal, control) for control in
                   (*controls, *edits, rate_eci_id, rate_wpm_id, pitch_eci_id, pitch_hz_id, 1))
        select_radio(modal, rate_eci_id, rate_wpm_id)
        select_radio(modal, pitch_eci_id, pitch_hz_id)
        assert user32.IsWindowEnabled(user32.GetDlgItem(modal, own_rate_value_id))
        assert not user32.IsWindowEnabled(user32.GetDlgItem(modal, rate_wpm_value_id))
        assert user32.IsWindowEnabled(user32.GetDlgItem(modal, pitch_value_id))
        assert not user32.IsWindowEnabled(user32.GetDlgItem(modal, pitch_hz_value_id))
        assert user32.SetDlgItemInt(modal, own_rate_value_id, 87, False)
        assert user32.SetDlgItemInt(modal, pitch_value_id, 72, False)
        select_radio_by_arrow(modal, rate_eci_id, rate_wpm_id, 0x28)  # Down
        select_radio_by_arrow(modal, pitch_eci_id, pitch_hz_id, 0x28)
        select_radio_by_arrow(modal, rate_wpm_id, rate_eci_id, 0x26)  # Up
        select_radio_by_arrow(modal, rate_eci_id, rate_wpm_id, 0x28)
        assert not user32.IsWindowEnabled(user32.GetDlgItem(modal, own_rate_value_id))
        assert user32.IsWindowEnabled(user32.GetDlgItem(modal, rate_wpm_value_id))
        assert not user32.IsWindowEnabled(user32.GetDlgItem(modal, pitch_value_id))
        assert user32.IsWindowEnabled(user32.GetDlgItem(modal, pitch_hz_value_id))
        assert user32.SetDlgItemInt(modal, rate_wpm_value_id, 210, False)
        assert user32.SetDlgItemInt(modal, pitch_hz_value_id, 151, False)
        assert user32.SetDlgItemInt(modal, own_volume_value_id, 42, False)
        close_modal(modal)
        assert not user32.IsWindowEnabled(user32.GetDlgItem(window, 114))  # Speed boost
        modal = open_modal()
        assert all(checked(modal, control) for control in controls)
        assert checked(modal, rate_wpm_id) and checked(modal, pitch_hz_id)
        assert [number(modal, control) for control in edits] == [87, 210, 72, 151, 42]
        # Every active value and checkbox must remain in the dialog's Tab cycle.
        tab_cycle = []
        current = user32.GetDlgItem(modal, own_rate_id)
        while current not in tab_cycle:
            tab_cycle.append(current)
            current = user32.GetNextDlgTabItem(modal, current, False)
            assert current and len(tab_cycle) < 20
        for control in (*controls, rate_wpm_value_id, pitch_hz_value_id, own_volume_value_id, 1):
            assert user32.GetDlgItem(modal, control) in tab_cycle, control
        set_checked(modal, own_rate_id, False)
        set_checked(modal, own_volume_id, False)
        assert not user32.IsWindowEnabled(user32.GetDlgItem(modal, rate_wpm_value_id))
        assert not user32.IsWindowEnabled(user32.GetDlgItem(modal, own_volume_value_id))
        print('SAPI controls, keyboard order, override persistence and enable states verified')
    finally:
        if saved_segmentation is not None and window and user32.IsWindow(window):
            set_checked(window, segmentation_id, saved_segmentation)
            set_checked(window, camel_id, saved_camel)
        if saved_clock is not None and window and user32.IsWindow(window):
            set_checked(window, clock_id, saved_clock)
        if saved and thread.is_alive():
            if not modal or not user32.IsWindow(modal):
                modal = open_modal()
            set_checked(modal, own_rate_id, True)
            set_checked(modal, own_pitch_id, True)
            set_checked(modal, own_volume_id, True)
            for control, value in zip((own_rate_value_id, rate_wpm_value_id, pitch_value_id,
                                       pitch_hz_value_id, own_volume_value_id), saved[1]):
                user32.SetDlgItemInt(modal, control, value, False)
            select_radio(modal, rate_wpm_id if saved[2] else rate_eci_id,
                         rate_eci_id if saved[2] else rate_wpm_id)
            select_radio(modal, pitch_hz_id if saved[3] else pitch_eci_id,
                         pitch_eci_id if saved[3] else pitch_hz_id)
            for control, old_state in zip((own_rate_id, own_pitch_id, own_volume_id), saved[0]):
                set_checked(modal, control, old_state)
        if modal and user32.IsWindow(modal):
            close_modal(modal)
        if saved_main and window and user32.IsWindow(window):
            set_checked(window, main_hz_id, False)
            user32.SetDlgItemInt(window, main_value_id, saved_main[0], False)
            set_checked(window, main_hz_id, True)
            user32.SetDlgItemInt(window, main_value_id, saved_main[1], False)
            set_checked(window, main_hz_id, saved_main[2])
        if window:
            user32.PostMessageW(window, wm_close, 0, 0)
        thread.join(timeout=8)
        assert not thread.is_alive(), 'Settings dialog did not close'
        assert result and result[0] >= 0, f'Settings dialog failed: {result}'


if __name__ == '__main__':
    main()
