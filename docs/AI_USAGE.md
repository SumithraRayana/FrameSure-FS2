# AI Usage and Development Contribution



## AI tools used



Claude (Anthropic) was used as an AI-assisted development tool throughout this project.



I used it to help interpret the FS-2 requirements, explore implementation approaches, generate and refine code, investigate bugs, improve tests, and prepare technical documentation.



AI assistance covered:



- FastAPI backend, database models, API endpoints and migrations.

- React and TypeScript frontend, video player and annotation interface.

- Frame extraction and frame-verification scripts.

- Docker configuration and application setup.

- Automated tests, debugging and technical documentation.



I treated AI-generated code as requiring review and verification rather than assuming it was correct.



## My contribution



My responsibility was to understand the assignment, run the application, validate its behaviour and assess whether the implemented workflows met the requirements.



My work included:



- Understanding the frame-accuracy requirement and why frame identity matters.

- Setting up and running the frontend, backend and database.

- Running the application through Docker Compose and verifying that the services started successfully.

- Testing frame navigation and checking that the displayed frame changed correctly.

- Testing bounding-box drawing and interaction.

- Checking annotation persistence while navigating between frames.

- Resizing the interface and checking annotation positioning.

- Downloading the generated COCO export.

- Reviewing application behaviour against the assignment requirements.

- Studying the implementation and its technical decisions to prepare for explaining the system.



Claude assisted with substantial portions of the implementation. I am transparent about that assistance. My focus was on validating the resulting application, understanding its components and verifying the workflows I demonstrated.



## How I verified the implementation



### Manual verification performed by me



I personally ran the application and checked:



- Opening and navigating through sample videos.

- Moving between frames and checking the displayed frame identity.

- Drawing and interacting with bounding boxes.

- Checking annotation availability after navigating between frames.

- Resizing the interface and checking annotation positioning.

- Downloading the COCO export.

- Trying invalid inputs and observing application behaviour.

- Starting the application using Docker Compose and checking service health.



### Automated verification documented in the development reports



The repository contains reports documenting:



- 61 backend tests.

- 57 frontend tests.

- Frame-jump accuracy checks on constant-frame-rate (CFR) and variable-frame-rate (VFR) clips.

- A browser workflow covering upload, annotation, reload, resizing, undo/redo, export and invalid input.



The recorded frame-jump results are 20/20 for the CFR clip and 20/20 for the VFR clip.



These are results documented in the development reports and are distinguished from my own manual verification.



## Bugs investigated during development



Issues documented during development included:



1. Invalid numeric input causing a server error.

2. Stale cached frames appearing after a database reset.

3. Annotation state leaking between videos.



Related technical explanations and verification details are documented in `VIDEO_FRAME_ACCURACY.md`.



## Technologies and third-party tools



The project uses:



- FastAPI, Python, SQLAlchemy and PostgreSQL.

- React, TypeScript, Vite and Vitest.

- OpenCV and NumPy.

- FFmpeg and ffprobe.

- Docker and Docker Compose.

- Playwright for browser testing.



Demo video attribution is documented in `sample_data/ATTRIBUTION.md`.



No confidential code or data from previous internships was used.



## Limitations and future improvements



Potential improvements include multi-reviewer collaboration, conflict handling, reviewer audit logs, background video processing and broader browser compatibility testing.



FrameSure is a functional take-home implementation, not a production-scale annotation platform. These improvements would be considered for a larger deployment.
