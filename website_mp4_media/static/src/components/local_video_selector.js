/** @odoo-module **/

import { _t } from "@web/core/l10n/translation";
import { KeepLast } from "@web/core/utils/concurrency";
import { useService } from "@web/core/utils/hooks";
import { TABS } from "@web_editor/components/media_dialog/media_dialog";
import { VideoSelector } from "@web_editor/components/media_dialog/video_selector";
import { onWillStart, useRef, useState } from "@odoo/owl";

export const LOCAL_VIDEO_MEDIA_TYPE = "website-local-video";
export const LOCAL_VIDEO_QUERY_KEY = "website_local_video";
export const LOCAL_VIDEO_HASH = "#website_local_video";

export function isMp4File(file) {
    const name = (file.name || "").toLowerCase();
    return file.type === "video/mp4" || (!file.type && name.endsWith(".mp4"));
}

export function isLocalVideoUrl(src) {
    if (!src) {
        return false;
    }
    try {
        const url = new URL(src, window.location.origin);
        return (
            url.pathname.startsWith("/web/content/") &&
            (url.hash === LOCAL_VIDEO_HASH ||
                url.searchParams.get(LOCAL_VIDEO_QUERY_KEY) === "1")
        );
    } catch {
        return false;
    }
}

export function getAttachmentIdFromUrl(src) {
    if (!src) {
        return null;
    }
    try {
        const match = new URL(src, window.location.origin).pathname.match(
            /^\/web\/content\/(\d+)/
        );
        return match ? Number.parseInt(match[1], 10) : null;
    } catch {
        return null;
    }
}

export function buildAttachmentVideoUrl(attachment, accessToken) {
    const params = new URLSearchParams();
    if (attachment.checksum) {
        params.set("unique", attachment.checksum);
    }
    if (!attachment.public && accessToken) {
        params.set("access_token", accessToken);
    }
    const query = params.toString();
    return `/web/content/${encodeURIComponent(attachment.id)}${
        query ? `?${query}` : ""
    }${LOCAL_VIDEO_HASH}`;
}

function getMediaBooleanOption(media, option, fallback) {
    const value = media?.dataset?.[option];
    if (value === "1" || value === "true") {
        return true;
    }
    if (value === "0" || value === "false") {
        return false;
    }
    const video = media?.matches?.("video") ? media : media?.querySelector?.("video");
    return video ? video.hasAttribute(option) : fallback;
}

export function createLocalVideoElement(video) {
    const wrapper = document.createElement("div");
    wrapper.dataset.oeExpression = video.src;
    wrapper.dataset.websiteLocalVideo = "1";
    wrapper.dataset.localVideoSrc = video.src;
    wrapper.dataset.attachmentId = String(video.attachmentId || video.id || "");
    wrapper.dataset.autoplay = video.autoplay ? "1" : "0";
    wrapper.dataset.loop = video.loop ? "1" : "0";
    wrapper.dataset.muted = video.muted ? "1" : "0";
    wrapper.dataset.controls = video.controls ? "1" : "0";

    const editableDisplay = document.createElement("div");
    editableDisplay.className = "css_editable_mode_display";

    const ratio = document.createElement("div");
    ratio.className = "media_iframe_video_size";
    ratio.contentEditable = "false";

    const player = document.createElement("video");
    player.className = "o_website_local_video";
    player.src = video.src;
    player.preload = "metadata";
    player.playsInline = true;
    player.contentEditable = "false";
    player.setAttribute("aria-label", video.name || _t("Local MP4 video"));
    player.toggleAttribute("autoplay", Boolean(video.autoplay));
    player.toggleAttribute("loop", Boolean(video.loop));
    player.toggleAttribute("muted", Boolean(video.muted));
    player.muted = Boolean(video.muted);
    player.toggleAttribute("controls", Boolean(video.controls));

    wrapper.append(editableDisplay, ratio, player);
    return wrapper;
}

export class LocalVideoSelector extends VideoSelector {
    setup() {
        super.setup();

        this.orm = useService("orm");
        this.notificationService = useService("notification");
        this.uploadService = useService("upload");
        this.keepLast = new KeepLast();
        this.fileInput = useRef("mp4-input");

        const initialSource = this._getInitialSource();
        const media = this.props.media;
        const isBackground = Boolean(this.props.isForBgVideo);
        this.localState = useState({
            mode: isLocalVideoUrl(initialSource)
                ? "local"
                : initialSource
                  ? "external"
                  : "local",
            attachments: [],
            isLoading: false,
            selectedId: getAttachmentIdFromUrl(initialSource),
            previewSrc: isLocalVideoUrl(initialSource) ? initialSource : "",
            autoplay:
                isBackground || getMediaBooleanOption(media, "autoplay", false),
            loop: isBackground || getMediaBooleanOption(media, "loop", false),
            muted: isBackground || getMediaBooleanOption(media, "muted", false),
            controls:
                !isBackground && getMediaBooleanOption(media, "controls", true),
        });

        onWillStart(async () => {
            await this.loadAttachments();
            if (this.localState.selectedId) {
                const attachment = this.localState.attachments.find(
                    (item) => item.id === this.localState.selectedId
                );
                if (attachment) {
                    await this.selectLocalVideo(attachment);
                }
            }
        });
    }

    get selectedAttachment() {
        return this.localState.attachments.find(
            (attachment) => attachment.id === this.localState.selectedId
        );
    }

    get localVideoDomain() {
        return [
            "|",
            ["public", "=", true],
            "&",
            ["res_model", "=", this.props.resModel],
            ["res_id", "=", this.props.resId || 0],
            ["mimetype", "=", "video/mp4"],
        ];
    }

    _getInitialSource() {
        const media = this.props.media;
        if (!media) {
            return "";
        }
        return (
            media.dataset.localVideoSrc ||
            media.dataset.oeExpression ||
            media.dataset.src ||
            media.getAttribute("src") ||
            media.querySelector("video")?.getAttribute("src") ||
            ""
        );
    }

    async syncOptionsWithUrl() {
        if (isLocalVideoUrl(this.state.urlInput)) {
            const attachmentId = getAttachmentIdFromUrl(this.state.urlInput);
            this.localState.mode = "local";
            this.localState.selectedId = attachmentId;
            this.localState.previewSrc = this.state.urlInput;
            this.state.src = "";
            this.state.errorMessage = "";
            this.props.errorMessages("");
            this.props.selectMedia({
                id: attachmentId || this.state.urlInput,
                attachmentId,
                src: this.state.urlInput,
                mediaType: LOCAL_VIDEO_MEDIA_TYPE,
                autoplay: this.localState.autoplay,
                loop: this.localState.loop,
                muted: this.localState.muted,
                controls: this.localState.controls,
            });
            return;
        }
        return super.syncOptionsWithUrl();
    }

    async loadAttachments() {
        this.localState.isLoading = true;
        try {
            const attachments = await this.keepLast.add(
                this.orm.call("ir.attachment", "search_read", [], {
                    domain: this.localVideoDomain,
                    fields: [
                        "name",
                        "mimetype",
                        "checksum",
                        "url",
                        "type",
                        "res_id",
                        "res_model",
                        "public",
                        "access_token",
                    ],
                    order: "id desc",
                    limit: 60,
                })
            );
            this.localState.attachments = attachments;
        } catch (error) {
            if (error.exceptionName !== "odoo.exceptions.AccessError") {
                throw error;
            }
            this.localState.attachments = [];
        } finally {
            this.localState.isLoading = false;
        }
    }

    async getAttachmentUrl(attachment) {
        let accessToken = attachment.access_token;
        if (!attachment.public && !accessToken) {
            [accessToken] = await this.orm.call(
                "ir.attachment",
                "generate_access_token",
                [attachment.id]
            );
            attachment.access_token = accessToken;
        }
        return buildAttachmentVideoUrl(attachment, accessToken);
    }

    previewAttachmentUrl(attachment) {
        return buildAttachmentVideoUrl(attachment, attachment.access_token);
    }

    async setMode(mode) {
        this.localState.mode = mode;
        this.props.errorMessages("");
        if (mode === "local") {
            this.state.errorMessage = "";
            if (this.selectedAttachment) {
                await this.selectLocalVideo(this.selectedAttachment);
            } else if (this.localState.previewSrc) {
                await this.syncOptionsWithUrl();
            } else {
                this.props.selectMedia({});
            }
            return;
        }
        this.localState.selectedId = null;
        this.localState.previewSrc = "";
        if (isLocalVideoUrl(this.state.urlInput)) {
            this.state.urlInput = "";
            this.state.src = "";
        }
        if (this.state.urlInput) {
            await this.syncOptionsWithUrl();
        } else {
            this.props.selectMedia({});
        }
    }

    openFileDialog() {
        this.fileInput.el.click();
    }

    async onFileInputChange() {
        const [file] = this.fileInput.el.files;
        if (!file) {
            return;
        }
        if (!isMp4File(file)) {
            this.notificationService.add(
                _t("Select a valid MP4 video file."),
                { type: "danger" }
            );
            this.fileInput.el.value = "";
            return;
        }
        await this.uploadService.uploadFiles(
            [file],
            {
                resModel: this.props.resModel,
                resId: this.props.resId,
                isImage: false,
            },
            async (attachment) => {
                if (attachment.mimetype !== "video/mp4") {
                    this.notificationService.add(
                        _t("The uploaded file is not a valid MP4 video."),
                        { type: "danger" }
                    );
                    return;
                }
                this.localState.attachments = [
                    attachment,
                    ...this.localState.attachments.filter(
                        (item) => item.id !== attachment.id
                    ),
                ];
                await this.selectLocalVideo(attachment);
            },
            this.props.setAbortUploadsCallback
        );
        if (this.fileInput.el) {
            this.fileInput.el.value = "";
        }
    }

    async selectLocalVideo(attachment) {
        const src = await this.getAttachmentUrl(attachment);
        this.localState.mode = "local";
        this.localState.selectedId = attachment.id;
        this.localState.previewSrc = src;
        this.state.errorMessage = "";
        this.props.errorMessages("");
        this.props.selectMedia({
            ...attachment,
            id: attachment.id,
            attachmentId: attachment.id,
            src,
            mediaType: LOCAL_VIDEO_MEDIA_TYPE,
            autoplay: this.localState.autoplay,
            loop: this.localState.loop,
            muted: this.localState.muted,
            controls: this.localState.controls,
        });
    }

    async toggleOption(option) {
        this.localState[option] = !this.localState[option];
        if (option === "autoplay" && this.localState.autoplay) {
            this.localState.muted = true;
        }
        if (this.selectedAttachment) {
            await this.selectLocalVideo(this.selectedAttachment);
        }
    }

    static async createElements(selectedMedia, { orm, rpc }) {
        return Promise.all(
            selectedMedia.map(async (video) => {
                if (video.mediaType !== LOCAL_VIDEO_MEDIA_TYPE) {
                    return super.createElements([video], { orm, rpc })[0];
                }
                let accessToken = video.access_token;
                if (!video.public && !accessToken && video.attachmentId) {
                    [accessToken] = await orm.call(
                        "ir.attachment",
                        "generate_access_token",
                        [video.attachmentId]
                    );
                }
                const src =
                    video.src ||
                    buildAttachmentVideoUrl(video, accessToken);
                return createLocalVideoElement({ ...video, src });
            })
        );
    }
}

LocalVideoSelector.template = "website_mp4_media.LocalVideoSelector";
LocalVideoSelector.components = VideoSelector.components;
LocalVideoSelector.defaultProps = VideoSelector.defaultProps;
LocalVideoSelector.mediaSpecificClasses = VideoSelector.mediaSpecificClasses;
LocalVideoSelector.mediaSpecificStyles = VideoSelector.mediaSpecificStyles;
LocalVideoSelector.mediaExtraClasses = VideoSelector.mediaExtraClasses;
LocalVideoSelector.tagNames = VideoSelector.tagNames;

TABS.VIDEOS.Component = LocalVideoSelector;
