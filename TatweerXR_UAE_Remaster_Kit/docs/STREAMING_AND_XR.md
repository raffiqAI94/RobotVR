# Streaming, Tailscale and XR verification

The existing remote browser connection must remain functional. Do not assume a WebRTC, WebGL, VNC or MJPEG path solely because the browser is involved. Trace current frontend code, connection and server processes; inspect video element/RTC stats or WebGL canvas as appropriate, and record sanitized results.

## If receiving rendered video
Compare the actual Unity source frame to the decoded browser frame at matching camera/view. Record native render size, negotiated codec, encoded resolution, frame rate, bitrate, jitter, packet loss, decode time, capture-to-display latency where measured, and input response. Use existing transport. Evaluate 1080p/1440p/4K only if supported; a higher bitrate cannot fix low-quality geometry. Hardware NVENC may help if supported by actual encoder. Measure rather than assuming use. Test frame pacing and motion under normal operating conditions. Adaptive fallback should not break controls; don't auto-change production config.

## If receiving 3D assets
The remote client renders them. Profile browser GPU, WebGL feature support, downloaded bytes, shader variants, texture limits, load time and memory. Reduce excessive draw calls and texture cost while keeping eye-level quality. Workstation GPU does not automatically render for remote browser simply because Tailscale is connected.

## Private connectivity
Use existing tailnet only. With authorization, `tailscale status`, `tailscale ping <approved-device>` and `tailscale netcheck` can verify connection type and latency. Do not share raw output containing device names or addresses in externally shared reports. Do not expose new public services, enable Funnel, alter ACLs/firewalls or route live controls without explicit permission. Use existing approved HTTPS for WebXR secure contexts. Use local Playwright/DevTools testing of approved staging URL; no credentials in screenshots or source.

## Quest 3
Identify if browser displays 2D video, locally rendered immersive WebXR, native app or remote stereoscopic XR. A flat video stream does not provide 6DoF, stereo or tracked-controller pose by itself. Verify headset mode in person, not from desktop browser alone. For true immersive mode test head rotation, translation, both eyes, controller interactions, refresh rate, dropped/reprojected frames and comfort. Record not tested if headset unavailable. Desktop target stable 60 FPS where practical; selected headset refresh target and budget only where applicable. Do not install new streaming products without approval.

## Regression and safety
Exercise scene switching, keyboard/mouse, elevation, zoom, inspection, existing controller inputs and disconnect/reconnect on isolated simulation. Use synthetic sensor data and verify live command paths are disabled at the backend. Do not send motion commands to real hardware during development. Maintain unchanged production rollback path.
