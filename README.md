---
title: Driver Drowsiness Detection
emoji: 🚘
colorFrom: blue
colorTo: green
sdk: docker
app_port: 7860
fullWidth: true
short_description: Real-time AI-assisted drowsiness monitoring with MobileNetV2 and MediaPipe.
---

# Driver Drowsiness Detection System

Real-time AI-assisted driver drowsiness detection using a MobileNetV2 image classifier, MediaPipe facial landmarks, temporal decision logic, FastAPI, and React.

The browser is the only camera owner: it transmits transient JPEG frames to the FastAPI service. No webcam frame is stored by this application.

## Deployment

This Hugging Face Space uses one Docker container. The React dashboard is built during image creation and served by FastAPI, while API calls use same-origin `/api/*` URLs. The container listens on port `7860`.

## Safety note

Experimental AI-assisted monitoring only. It is not a medical device or a substitute for safe driving practices.
