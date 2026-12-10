"""Tests for custom download/cookie/history paths (env, settings, CLI)."""

import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import pytest
from pydantic import ValidationError
from typer.testing import CliRunner

from src.beacon_dl.config import Settings, apply_settings_overrides, settings
from src.beacon_dl.content import (
    ContentMetadata,
    SubtitleTrack,
    VideoContent,
    VideoSource,
)
from src.beacon_dl.downloader import BeaconDownloader
from src.beacon_dl.history import DownloadHistory
from src.beacon_dl.main import app

pytestmark = pytest.mark.unit

runner = CliRunner()
URL = "https://beacon.tv/content/c4-e007-on-the-scent"


@pytest.fixture(autouse=True)
def restore_settings():
    saved = {name: getattr(settings, name) for name in Settings.model_fields}
    yield
    for name, value in saved.items():
        setattr(settings, name, value)


@pytest.fixture
def cookie_file(tmp_path):
    path = tmp_path / "cookies.txt"
    path.write_text("# Netscape HTTP Cookie File\n")
    return path


@pytest.fixture
def mock_cookie_lookup(cookie_file):
    with patch("src.beacon_dl.main.get_cookie_file", return_value=cookie_file):
        yield cookie_file


class TestSettingsPaths:
    def test_env_paths_accept_missing_download_dir(self, tmp_path, monkeypatch):
        download = tmp_path / "not-created-yet" / "downloads"
        monkeypatch.setenv("DOWNLOAD_PATH", str(download))
        monkeypatch.setenv("COOKIE_PATH", str(tmp_path / "c.txt"))
        monkeypatch.setenv("HISTORY_DB_PATH", str(tmp_path / "h" / "hist.db"))
        parsed = Settings()
        assert parsed.download_path == download
        assert parsed.cookie_path == tmp_path / "c.txt"
        assert parsed.history_db_path == tmp_path / "h" / "hist.db"
        assert not download.exists()

    def test_existing_file_as_download_path_rejected(self, tmp_path):
        file_path = tmp_path / "a-file"
        file_path.write_text("x")
        with pytest.raises(ValidationError):
            Settings(download_path=file_path)

    @pytest.mark.parametrize(
        "kwargs",
        [
            {"cookie_path": "cookies.bin"},
            {"cookie_path": "no-suffix"},
            {"history_db_path": "history.txt"},
            {"history_db_path": "history"},
        ],
    )
    def test_bad_suffixes_rejected(self, kwargs):
        with pytest.raises(ValidationError):
            Settings(**kwargs)

    def test_apply_overrides_validates_and_keeps_old_on_error(self, tmp_path):
        before = settings.cookie_path
        with pytest.raises(ValidationError):
            apply_settings_overrides(cookie_path=tmp_path / "bad.bin")
        assert settings.cookie_path == before

        target = tmp_path / "missing" / "cookies.txt"
        apply_settings_overrides(cookie_path=target)
        assert settings.cookie_path == target
        assert not target.exists()


class TestImportSafety:
    def test_import_and_help_with_missing_download_path(self, tmp_path):
        env = {
            **os.environ,
            "DOWNLOAD_PATH": str(tmp_path / "missing" / "downloads"),
            "COOKIE_PATH": str(tmp_path / "missing" / "cookies.txt"),
            "HISTORY_DB_PATH": str(tmp_path / "missing" / "hist.db"),
        }
        code = (
            "from src.beacon_dl.main import app;"
            "from src.beacon_dl.config import settings;"
            "print(settings.download_path)"
        )
        result = subprocess.run(
            [sys.executable, "-c", code],
            env=env,
            capture_output=True,
            text=True,
            timeout=60,
        )
        assert result.returncode == 0, result.stderr
        assert "missing" in result.stdout

        help_result = runner.invoke(app, ["--help"])
        assert help_result.exit_code == 0, help_result.output


class TestHistoryAndAuthPaths:
    def test_history_default_uses_settings_and_creates_parent(self, tmp_path):
        db = tmp_path / "nested" / "hist.db"
        apply_settings_overrides(history_db_path=db)
        history = DownloadHistory()
        assert history.db_path == db
        assert db.exists()

    def test_get_cookie_file_uses_settings_path(self, tmp_path, monkeypatch):
        from src.beacon_dl.auth import get_cookie_file

        cookie = tmp_path / "custom" / "my-cookies.txt"
        cookie.parent.mkdir(parents=True)
        cookie.write_text("# Netscape HTTP Cookie File\n")
        apply_settings_overrides(cookie_path=cookie)
        monkeypatch.setattr(settings, "beacon_username", None)
        monkeypatch.setattr(settings, "beacon_password", None)
        assert get_cookie_file() == cookie

    def test_write_cookies_creates_parent_dir(self, tmp_path):
        from src.beacon_dl.auth import _write_netscape_cookies

        target = tmp_path / "new" / "dir" / "cookies.txt"
        _write_netscape_cookies(
            [
                {
                    "domain": ".beacon.tv",
                    "path": "/",
                    "secure": True,
                    "expires": 9999999999,
                    "name": "beacon-session",
                    "value": "token",
                }
            ],
            target,
        )
        assert target.exists()


class TestDownloaderOutputDir:
    def test_download_slug_creates_output_and_history_dirs(
        self, tmp_path, cookie_file, monkeypatch
    ):
        monkeypatch.chdir(tmp_path)
        output_dir = tmp_path / "a" / "b" / "downloads"
        history_db = tmp_path / "state" / "hist.db"
        downloader = BeaconDownloader(
            cookie_file, output_dir=output_dir, history_db_path=history_db
        )
        assert not output_dir.exists()  # not created at construction

        content = VideoContent(
            metadata=ContentMetadata(
                id="test-id",
                title="C4 E006 | Knives and Thorns",
                slug="c4-e006-knives-and-thorns",
                season_number=4,
                episode_number=6,
                duration=100,
                description="Test",
                collection_name="Campaign 4",
            ),
            sources=[
                VideoSource(
                    url="https://example.com/v.mp4",
                    label="1080p",
                    width=1920,
                    height=1080,
                    bitrate=1000,
                    file_type="video/mp4",
                )
            ],
            subtitles=[
                SubtitleTrack(
                    url="https://example.com/s.vtt", label="English", language="eng"
                )
            ],
            hls_url=None,
        )
        with (
            patch("src.beacon_dl.downloader.get_video_content", return_value=content),
            patch.object(BeaconDownloader, "_download_file", return_value=None),
            patch.object(BeaconDownloader, "_merge_files") as mock_merge,
        ):
            mock_merge.side_effect = lambda v, s, out: out.write_bytes(b"video")
            downloader.download_slug("c4-e006-knives-and-thorns")

        assert output_dir.is_dir()
        assert list(output_dir.glob("*.mkv"))
        assert history_db.exists()
        record = DownloadHistory(history_db).get_download("test-id")
        assert record is not None
        assert "/" not in record.filename  # bare filename, dir-independent


class TestCliPathParity:
    @patch("src.beacon_dl.main.BeaconDownloader")
    def test_download_subcommand_paths(
        self, mock_downloader, mock_cookie_lookup, tmp_path
    ):
        out = tmp_path / "dl"
        hist = tmp_path / "hist.db"
        result = runner.invoke(
            app,
            [
                "download",
                "-c",
                str(mock_cookie_lookup),
                "-o",
                str(out),
                "--history-db-path",
                str(hist),
                URL,
            ],
        )
        assert result.exit_code == 0, result.output
        kwargs = mock_downloader.call_args.kwargs
        assert Path(kwargs["output_dir"]) == out
        assert Path(kwargs["history_db_path"]) == hist
        assert settings.cookie_path == mock_cookie_lookup

    @patch("src.beacon_dl.main.BeaconDownloader")
    def test_root_paths_before_bare_url(
        self, mock_downloader, mock_cookie_lookup, tmp_path
    ):
        out = tmp_path / "dl"
        result = runner.invoke(
            app, ["-c", str(mock_cookie_lookup), "-o", str(out), URL]
        )
        assert result.exit_code == 0, result.output
        assert Path(mock_downloader.call_args.kwargs["output_dir"]) == out
        mock_downloader.return_value.download_url.assert_called_once_with(URL)

    @patch("src.beacon_dl.main.BeaconDownloader")
    def test_root_paths_no_subcommand(
        self, mock_downloader, mock_cookie_lookup, tmp_path
    ):
        out = tmp_path / "dl"
        with patch("src.beacon_dl.main.BeaconGraphQL") as mock_graphql:
            mock_graphql.return_value.get_latest_episode.return_value = {
                "slug": "latest",
                "title": "Latest",
            }
            result = runner.invoke(app, ["-c", str(mock_cookie_lookup), "-o", str(out)])
        assert result.exit_code == 0, result.output
        assert Path(mock_downloader.call_args.kwargs["output_dir"]) == out

    @patch("src.beacon_dl.main.BeaconDownloader")
    def test_paths_after_bare_url(self, mock_downloader, mock_cookie_lookup, tmp_path):
        out = tmp_path / "dl"
        result = runner.invoke(app, [URL, "-o", str(out)])
        assert result.exit_code == 0, result.output
        assert Path(mock_downloader.call_args.kwargs["output_dir"]) == out

    @patch("src.beacon_dl.main.BeaconDownloader")
    def test_invalid_cookie_path_rejected(
        self, mock_downloader, mock_cookie_lookup, tmp_path
    ):
        result = runner.invoke(app, ["download", "-c", str(tmp_path / "bad.bin"), URL])
        assert result.exit_code == 2, result.output
        mock_downloader.assert_not_called()

    @patch("src.beacon_dl.main.BeaconDownloader")
    def test_invalid_history_path_rejected(
        self, mock_downloader, mock_cookie_lookup, tmp_path
    ):
        result = runner.invoke(app, ["--history-db-path", "hist.txt", "download", URL])
        assert result.exit_code == 2, result.output
        mock_downloader.assert_not_called()

    def test_output_before_other_subcommand_rejected(self, tmp_path):
        result = runner.invoke(app, ["-o", str(tmp_path / "dl"), "history"])
        assert result.exit_code == 2, result.output

    @patch("src.beacon_dl.main.BeaconDownloader")
    def test_history_subcommand_path(self, mock_downloader, tmp_path):
        db = tmp_path / "nested" / "hist.db"
        result = runner.invoke(app, ["history", "--history-db-path", str(db)])
        assert result.exit_code == 0, result.output
        assert db.exists()

        db2 = tmp_path / "nested2" / "hist.db"
        result = runner.invoke(app, ["--history-db-path", str(db2), "history"])
        assert result.exit_code == 0, result.output
        assert db2.exists()

    @patch("src.beacon_dl.main.BeaconDownloader")
    def test_batch_download_paths(self, mock_downloader, mock_cookie_lookup, tmp_path):
        out = tmp_path / "dl"
        hist = tmp_path / "hist.db"
        with patch("src.beacon_dl.main.BeaconGraphQL") as mock_graphql:
            mock_graphql.return_value.get_series_episodes.return_value = [
                {
                    "slug": "ep1",
                    "title": "Ep 1",
                    "seasonNumber": 1,
                    "episodeNumber": 1,
                }
            ]
            result = runner.invoke(
                app,
                [
                    "batch-download",
                    "campaign-4",
                    "-c",
                    str(mock_cookie_lookup),
                    "-o",
                    str(out),
                    "--history-db-path",
                    str(hist),
                ],
            )
        assert result.exit_code == 0, result.output
        kwargs = mock_downloader.call_args.kwargs
        assert Path(kwargs["output_dir"]) == out
        assert Path(kwargs["history_db_path"]) == hist

    @patch("src.beacon_dl.main.BeaconDownloader")
    def test_config_shows_paths(self, mock_downloader, tmp_path):
        out = tmp_path / "missing-downloads"
        result = runner.invoke(
            app,
            [
                "config",
                "-o",
                str(out),
                "--history-db-path",
                str(tmp_path / "hist.db"),
                "-c",
                str(tmp_path / "cookies.txt"),
            ],
        )
        assert result.exit_code == 0, result.output
        assert settings.download_path == out
        assert settings.history_db_path == tmp_path / "hist.db"
        assert settings.cookie_path == tmp_path / "cookies.txt"
        assert not out.exists()

    @patch("src.beacon_dl.main.BeaconDownloader")
    def test_existing_file_as_output_dir_rejected(
        self, mock_downloader, mock_cookie_lookup, tmp_path
    ):
        file_path = tmp_path / "a-file"
        file_path.write_text("x")
        result = runner.invoke(app, ["download", "-o", str(file_path), URL])
        assert result.exit_code == 2, result.output
        mock_downloader.assert_not_called()

    def test_check_new_history_path(self, mock_cookie_lookup, tmp_path):
        db = tmp_path / "nested" / "hist.db"
        with patch("src.beacon_dl.main.BeaconGraphQL") as mock_graphql:
            mock_graphql.return_value.get_latest_episode.return_value = {
                "slug": "ep1",
                "title": "Ep 1",
                "seasonNumber": 4,
                "episodeNumber": 1,
                "releaseDate": "2026-01-01",
                "duration": 1000,
            }
            result = runner.invoke(app, ["check-new", "--history-db-path", str(db)])
        assert result.exit_code == 0, result.output
        assert db.exists()
