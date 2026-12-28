/** @odoo-module **/

import publicWidget from "@web/legacy/js/public/public_widget";
import "@website/js/content/snippets.animation";
import { isLocalVideoUrl } from "../components/local_video_selector";

function createVideoPlayer(src, options = {}) {
    const video = document.createElement("video");
    video.className = options.className || "o_website_local_video";
    video.src = src;
    video.preload = options.preload || "metadata";
    video.playsInline = true;
    video.muted = options.muted !== false;
    video.toggleAttribute("muted", video.muted);
    video.toggleAttribute("autoplay", Boolean(options.autoplay));
    video.toggleAttribute("loop", Boolean(options.loop));
    video.toggleAttribute("controls", Boolean(options.controls));
    video.setAttribute("aria-label", options.ariaLabel || "MP4 video");
    return video;
}

function startPlayback(video) {
    if (video.autoplay) {
        const playback = video.play();
        playback?.catch(() => {});
    }
}

publicWidget.registry.mediaVideo.include({
    start() {
        if (this.el.dataset.websiteLocalVideo !== "1") {
            return this._super(...arguments);
        }
        let video = this.el.querySelector(":scope > video");
        if (!video) {
            if (!this.el.querySelector(":scope > .css_editable_mode_display")) {
                const editableDisplay = document.createElement("div");
                editableDisplay.className = "css_editable_mode_display";
                this.el.append(editableDisplay);
            }
            if (!this.el.querySelector(":scope > .media_iframe_video_size")) {
                const ratio = document.createElement("div");
                ratio.className = "media_iframe_video_size";
                ratio.contentEditable = "false";
                this.el.append(ratio);
            }
            video = createVideoPlayer(this.el.dataset.localVideoSrc, {
                autoplay: this.el.dataset.autoplay === "1",
                loop: this.el.dataset.loop === "1",
                muted: this.el.dataset.muted === "1",
                controls: this.el.dataset.controls === "1",
            });
            this.el.append(video);
        }
        const result = publicWidget.Widget.prototype.start.apply(this, arguments);
        return Promise.resolve(result).then(() => startPlayback(video));
    },

    destroy() {
        if (this.el.dataset.websiteLocalVideo !== "1") {
            return this._super(...arguments);
        }
        if (this.editableMode) {
            this.el.replaceChildren();
        }
        return publicWidget.Widget.prototype.destroy.apply(this, arguments);
    },
});

publicWidget.registry.backgroundVideo.include({
    _appendBgVideo() {
        if (!isLocalVideoUrl(this.videoSrc)) {
            return this._super(...arguments);
        }

        const oldContainer =
            this.$bgVideoContainer || this.$("> .o_bg_video_container");
        const container = document.createElement("div");
        container.className = "o_bg_video_container";

        const loading = document.createElement("div");
        loading.className =
            "o_bg_video_loading d-flex justify-content-center align-items-center text-primary";
        loading.innerHTML =
            '<div class="spinner-border" role="status"><span class="visually-hidden">Loading...</span></div>';

        const video = createVideoPlayer(this.videoSrc, {
            className: "o_bg_video_iframe o_website_local_bg_video fade",
            autoplay: true,
            loop: true,
            muted: true,
            controls: false,
            preload: "auto",
            ariaLabel: "Background MP4 video",
        });
        video.id = this.iframeID;

        container.append(loading, video);
        this.$bgVideoContainer = $(container);
        this.$iframe = $(video);

        const onReady = () => {
            loading.remove();
            this._adjustIframe();
            startPlayback(video);
        };
        video.addEventListener("loadeddata", onReady, { once: true });
        video.addEventListener("error", () => loading.remove(), { once: true });

        this.$bgVideoContainer.prependTo(this.$el);
        oldContainer.remove();
        this._adjustIframe();
        startPlayback(video);
    },

    _adjustIframe() {
        if (!isLocalVideoUrl(this.videoSrc)) {
            return this._super(...arguments);
        }
        if (!this.$iframe) {
            return;
        }
        this.$iframe.css({
            width: "100%",
            height: "100%",
            insetInlineStart: "0",
            insetBlockStart: "0",
        });
        this.$iframe.addClass("show");
    },
});
