# API Documentation

## Base URL and Authentication

The ExampleCRM REST API is available at `https://api.example.com/v1`. All requests must be authenticated using a Bearer token included in the `Authorization` header. API tokens are generated from the Settings > Developer section of the CRM dashboard. Each token is scoped to a specific user and set of permissions (read-only, standard, or admin). Tokens should be kept secret and rotated every 90 days. Requests made without valid authentication return a `401 Unauthorized` response.

## Rate Limits

Rate limits vary by plan. Professional accounts are limited to 1,000 requests per hour. Enterprise accounts may make up to 10,000 requests per hour. Rate limit headers (`X-RateLimit-Limit`, `X-RateLimit-Remaining`, `X-RateLimit-Reset`) are included in every API response. Exceeding the limit returns a `429 Too Many Requests` status. Customers may request a rate limit increase by contacting support; increases are evaluated on a case-by-case basis.

## Key Endpoints

The API exposes the following primary resources. `GET /users` returns a paginated list of users in the organization, with optional filters for role, status, and department. `POST /tickets` creates a new support or sales ticket; the request body must include `title`, `description`, and `priority` fields. `GET /analytics` returns aggregated metrics including pipeline value, conversion rates, and activity logs; date range filters are passed as query parameters. All endpoints return JSON responses and support standard HTTP methods (GET, POST, PUT, DELETE).

## Webhooks

Webhooks allow your application to receive real-time notifications when events occur in your CRM account. Supported event types include `ticket.created`, `contact.updated`, `deal.won`, and `user.registered`. Webhook payloads are sent via HTTP POST to a customer-defined endpoint URL. Each payload includes an event type, timestamp, and the full resource object. Endpoints must return a `200 OK` status within 5 seconds; failed deliveries are retried up to 3 times with exponential backoff. Webhook secrets can be configured to verify payload signatures using HMAC-SHA256.

## SDKs

Official SDKs are available for Python and JavaScript to simplify API integration. The Python SDK (`examplecrm-python`) supports async and sync clients, automatic retry on rate limits, and typed models for all resources. The JavaScript SDK (`examplecrm-js`) works in Node.js and browser environments, includes TypeScript definitions, and supports Promise-based and callback-style calls. Both SDKs are open source and published on PyPI and npm respectively. Community-maintained SDKs for Ruby, PHP, and Go are also available but are not officially supported.
