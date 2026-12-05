## INTRO ABOUT THE TASK
We care more about a correct, well-reasoned core than about a large number of
features. Do not spend time on things that are not critical. If anything is unclear, ASK. Asking good clarifying questions is encouraged and is part of what we look for.


## The Problem: Theatre Seat Booking
Build a small web application (backend and frontend) where users book seats for shows in theatres.
• There are multiple theatres. Each theatre has exactly one screen (hall) with a fixed seat layout, for example rows A to J with 10 seats per row. Different theatres may have different layouts.
• An admin creates shows for a theatre: movie name, date and start time.
• A user selects a theatre, picks a show, sees a seat map showing available and booked seats, selects one or more seats, and books them.
• A user can view their bookings (for example, by looking them up with their phone number) and cancel a booking. Cancelled seats become available again.

## CORE REQUIREMENT (MUST HAVE)
• Concurrent users. The system must work correctly when many users are browsing and booking seats for the same show at the same time.
• Multiple seats per booking. A user can select and book several seats in one booking.
• Edge cases. Identify the edge cases in a booking system and handle them correctly, with clear messages to the user. We will test your app with these.

• Sensible database design using a relational database (PostgreSQL).
• A REST API for the flows above, with proper status codes and error messages.
• Seed data: at least 2 theatres with shows, so we can use the app right away.

## FRONTEND UI
• A usable UI: we will actually use your app. Seat selection, booking, errors and cancellation should work smoothly and be easy to understand. This is a full stack role, so a clean, well-designed UI is a clear plus.


## BONUS REQUIREMENT
• Temporary seat hold: when a user selects seats and goes to "checkout", hold those seats for 5 minutes so nobody else can take them. If the booking is not confirmed in time, the seats are released automatically. (No real payment is needed; a "Confirm" button is enough.)
• Automated tests for the booking logic.

## OUT OF SCOPE (DO NOT SPEND TIME ON THESE)
• Login, signup and authentication (a name and phone number on the booking is enough; the admin screen can be an open page)
• Payments, pricing, offers, emails or notifications
• Multiple screens per theatre
• Cloud deployment


## TECHNOLOGY TO USE
- Backend: FastAPI
- Frontend: React (Vite preferred). Any component or CSS library is fine.
- Database: PostgreSQL
- Docker (required): see the next section.

## DOCKER SETUP (REQUIRED)
We will run your app on our machine, so it must start with one command. A single Dockerfile is not enough. IfDocker is new to you, learning it is part of the exercise. You need:

• backend/Dockerfile and frontend/Dockerfile.
• A docker-compose.yml in the repository root with three services: db (PostgreSQL or MySQL image),
backend and frontend, with ports exposed so we can open the app in a browser.

Database tables (migrations) and seed data must be created automatically when the containers start. We should not need to run any extra commands.
• The backend must wait until the database is ready. Tip: add a healthcheck to the db service and use depends_on with condition: service_healthy, or add retry logic when connecting.
• All settings (database URL, ports and so on) must have working default values in the compose file or a committed .env.example. Never commit real secrets.
• The README must state the URLs to open, for example http://localhost:5173 for the app and
http://localhost:8080 for the API.
