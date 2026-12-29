{
    "name": "Website MP4 Media",
    "summary": "Upload and reuse local MP4 videos from the native Odoo 17 Website media dialog.",
    "version": "17.0.1.0.0",
    "category": "Website/Website",
    "author": "JDA SOLUTIONS",
    "maintainer": "JDA SOLUTIONS",
    "license": "LGPL-3",
    "website": "https://julesprog963-stack.github.io/odoo-modulos-jda/#/modulo/website_mp4_media",
    "depends": ["website", "web_editor"],
    "images": ["static/description/main_screenshot.png"],
    "assets": {
        "web_editor.assets_media_dialog": [
            "website_mp4_media/static/src/components/local_video_selector.js",
            "website_mp4_media/static/src/components/local_video_selector.xml",
            "website_mp4_media/static/src/components/local_video_selector.scss",
        ],
        "web.assets_frontend": [
            "website_mp4_media/static/src/js/local_video_player.js",
            "website_mp4_media/static/src/scss/local_video_player.scss",
        ],
        "website.assets_wysiwyg": [
            "website_mp4_media/static/src/js/background_video_editor.js",
        ],
        "web.qunit_suite_tests": [
            "website_mp4_media/static/tests/local_video_tests.js",
        ],
    },
    "installable": True,
    "application": False,
}
