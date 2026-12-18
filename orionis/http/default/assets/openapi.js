"use strict";

SwaggerUIBundle({
    dom_id: "#swagger-ui",
    url: "/openapi.json",
    deepLinking: true,
    filter: true,
    validatorUrl: "none",
    queryConfigEnabled: false,
    persistAuthorization: false,
    requestInterceptor(request) {
        const url = new URL(request.url, window.location.href);
        if (url.origin !== window.location.origin) {
            throw new Error("Only same-origin API requests are allowed.");
        }
        request.credentials = "same-origin";
        return request;
    },
});
