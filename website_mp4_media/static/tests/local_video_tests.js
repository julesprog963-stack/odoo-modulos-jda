/** @odoo-module **/

import {
    buildAttachmentVideoUrl,
    createLocalVideoElement,
    getAttachmentIdFromUrl,
    isLocalVideoUrl,
    isMp4File,
} from "../src/components/local_video_selector";

QUnit.module("Website MP4 Media");

QUnit.test("accepts only MP4 uploads", (assert) => {
    assert.ok(isMp4File({ name: "product.mp4", type: "video/mp4" }));
    assert.ok(isMp4File({ name: "PRODUCT.MP4", type: "" }));
    assert.notOk(isMp4File({ name: "product.webm", type: "video/webm" }));
});

QUnit.test("builds a marked attachment URL", (assert) => {
    const src = buildAttachmentVideoUrl({
        id: 42,
        checksum: "abc123",
        public: true,
    });
    assert.strictEqual(
        src,
        "/web/content/42?unique=abc123#website_local_video"
    );
    assert.ok(isLocalVideoUrl(src));
    assert.strictEqual(getAttachmentIdFromUrl(src), 42);
});

QUnit.test("includes the access token for private attachments", (assert) => {
    const src = buildAttachmentVideoUrl(
        { id: 7, checksum: "sum", public: false },
        "secret token"
    );
    assert.ok(src.includes("access_token=secret+token"));
});

QUnit.test("creates a playable local video wrapper", (assert) => {
    const element = createLocalVideoElement({
        id: 9,
        attachmentId: 9,
        src: "/web/content/9#website_local_video",
        name: "demo.mp4",
        autoplay: true,
        loop: true,
        muted: true,
        controls: false,
    });
    const video = element.querySelector("video");

    assert.strictEqual(element.dataset.websiteLocalVideo, "1");
    assert.strictEqual(element.dataset.attachmentId, "9");
    assert.ok(video.autoplay);
    assert.ok(video.loop);
    assert.ok(video.muted);
    assert.notOk(video.controls);
    assert.strictEqual(video.getAttribute("aria-label"), "demo.mp4");
});
