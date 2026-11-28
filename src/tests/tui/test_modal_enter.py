"""Enter acts on the first row of a picker as it opens: a list filled after mounting starts with no highlight."""

from src.tests.tui.waits import settle
from src.tui.screens.download_picker_modal import DownloadPickerModal
from src.tui.screens.video_action_modal import VideoActionModal

ENTRY = {"id": "abc123def45", "title": "A video"}


async def test_enter_picks_the_first_action_of_the_row_menu(quiet_app):
    picked = []
    async with quiet_app.run_test(size=(100, 30)) as pilot:
        quiet_app.push_screen(VideoActionModal(ENTRY), picked.append)
        await settle(quiet_app, pilot)
        await pilot.press("enter")
        await settle(quiet_app, pilot)
    assert picked == ["watch"]


async def test_enter_twice_picks_a_download_type_and_quality(quiet_app):
    picked = []
    async with quiet_app.run_test(size=(100, 30)) as pilot:
        quiet_app.push_screen(DownloadPickerModal("A video"), picked.append)
        await settle(quiet_app, pilot)
        await pilot.press("enter")
        await settle(quiet_app, pilot)
        await pilot.press("enter")
        await settle(quiet_app, pilot)
    assert picked and picked[0][0] == "video"
