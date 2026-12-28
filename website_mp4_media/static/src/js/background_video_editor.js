/** @odoo-module **/

import options from "@web_editor/js/editor/snippets.options";
import "@website/js/editor/snippets.options";

const VideoPicker = options.userValueWidgetsRegistry["we-videopicker"];

VideoPicker.include({
    _onEditMedia() {
        const dummyElement = document.createElement("iframe");
        this._openDialog(dummyElement, {
            videos: true,
            save: (media) => {
                const video = media.querySelector("video");
                const iframe = media.querySelector("iframe");
                this._value =
                    video?.getAttribute("src") ||
                    iframe?.getAttribute("src") ||
                    "";
                this._onUserValueChange();
            },
        });
    },
});

options.registry.BackgroundVideo.include({
    _computeWidgetState(methodName, params) {
        if (
            methodName === "background" &&
            this.$target[0].classList.contains("o_background_video")
        ) {
            return (
                this.$target[0].dataset.bgVideoSrc ||
                this.$("> .o_bg_video_container video").attr("src") ||
                this.$("> .o_bg_video_container iframe").attr("src") ||
                ""
            );
        }
        return this._super(methodName, params);
    },
});
