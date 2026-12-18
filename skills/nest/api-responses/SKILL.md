---
name: api-responses
description: Use when adding or changing a NestJS route or JSON response shape, the success envelope or its interceptor, the exception filter, error codes, paginated list output, the Swagger API docs, or how validation, auth, rate-limit, database, and unexpected errors reach the client.
---

# API responses

Applies to: `src/common/**`, `src/app.module.ts`, `src/main.ts`, and the API-docs decorators on `src/**/controllers/*.controller.ts`. Project guidance and existing conventions win over these defaults.

## Envelope

Every JSON body has exactly these three keys:

| Key | Success | Failure |
|---|---|---|
| `success` | `true` | `false` |
| `data` | Output DTO, `{ items, nextCursor }` for paginated lists, or `null` | `null` |
| `error` | `null` | `{ code, message, details? }` |

`code` is a stable string from one `ErrorCode` map, and clients branch on it rather than on `message` or the status. `details` lists `{ path, message }` per invalid field, for validation errors only.

## Rules

- Handlers return output DTOs. One interceptor wraps successes and one `@Catch()` filter renders every error, both registered as `APP_INTERCEPTOR` and `APP_FILTER` providers in `AppModule` so e2e apps get them. Controllers never build envelopes or catch.
- Keep the real status: 200, 201, or 202 for success, and the real 4xx or 5xx for failure. A success without data is 200 with `data: null`, because a 204 can't carry the envelope.
- Actions throw the project's coded error, an `HttpException` subclass carrying `code`, through small factories such as `notFound('Project')`. New codes go in the `ErrorCode` map.
- The filter maps, in order:
  - coded errors to their status and `code`;
  - nestjs-zod's `ZodValidationException` to 400 `VALIDATION_ERROR`, with `details` from `getZodError().issues`;
  - `ThrottlerException` to 429, and other `HttpException`s to their status with a generic code;
  - database errors a repository didn't translate: SQLSTATE `23505` (unique) and `23503` (foreign key) to 409, read with the helper from `database` (on Prisma, `P2002` and `P2003` to 409 and `P2025` to 404);
  - anything else to 500 `INTERNAL_ERROR`.
- Repositories turn expected database errors into specific codes, such as `EMAIL_ALREADY_REGISTERED` (see `database`). The filter's database mapping only catches the rest.
- 5xx bodies carry a generic message, never exception text, SQL, stack traces, or file paths. Log the route template, status, code, and error type server-side, never the body or parameters.
- Streams and file downloads skip the envelope.

## API docs

Every Nest app serves Swagger docs. The official `nestjs-production` skill (its OpenAPI section and `references/production.md`) has the `@nestjs/swagger` setup; these rules add to it.

- The shared HTTP setup function that `main.ts` and the e2e tests call (see `architecture`) builds the document with `DocumentBuilder` and `SwaggerModule.createDocument()`, and serves it with `SwaggerModule.setup('docs', app, …)`, so the UI is at `/docs` and the JSON at `/docs-json`, in every environment except production. Decorators with nothing serving them aren't docs.
- Request schemas come from the validation schema, never from a hand-written `@ApiBody` or `@ApiProperty`, so the docs can't drift from what's validated. `@Body({ schema })` and `@Query({ schema })` with a Zod 4.2+ schema convert on their own. A `createZodDto` class from `nestjs-zod` converts too, once the document goes through `cleanupOpenApiDoc()` from `nestjs-zod`, which strips its internal markers.
- Response schemas come from the same Zod schemas as the response itself: the output schema in `schemas/<Entity>.schema.ts` (see `dtos`), wrapped in the envelope schema. `@nestjs/swagger` 12 takes a Zod schema directly as `@ApiResponse({ standardSchema })`.
- Every route documents its success status with the `{ success: true, data, error: null }` envelope, and each failure status it can return (400, 401, 403, 404, 409, 429, as the route can produce them) with the `{ success: false, data: null, error }` envelope, through one shared `@ApiEnvelope()` decorator. Never write an envelope or a field list out by hand in a decorator.
- Tag each controller with `@ApiTags('<feature>')`, and mark authenticated ones with `@ApiBearerAuth()`.

`src/common/envelope.schema.ts` holds the envelope schemas the interceptor and filter produce:

```ts
import { z } from 'zod';

export const ErrorSchema = z.object({
  code: z.string(),
  message: z.string(),
  details: z.array(z.object({ path: z.string(), message: z.string() })).optional(),
});

export const successEnvelope = <T extends z.ZodType>(data: T) =>
  z.object({ success: z.literal(true), data, error: z.null() });

export const FailureEnvelopeSchema = z.object({ success: z.literal(false), data: z.null(), error: ErrorSchema });
```

`src/common/api-envelope.decorator.ts`:

```ts
import { applyDecorators, HttpStatus } from '@nestjs/common';
import { ApiResponse } from '@nestjs/swagger';
import type { z } from 'zod';
import { FailureEnvelopeSchema, successEnvelope } from './envelope.schema.js';

export function ApiEnvelope(status: HttpStatus, data: z.ZodType, failures: HttpStatus[]): MethodDecorator {
  return applyDecorators(
    ApiResponse({ status, description: 'Success', standardSchema: successEnvelope(data) }),
    ...failures.map((failure) =>
      ApiResponse({ status: failure, description: HttpStatus[failure], standardSchema: FailureEnvelopeSchema }),
    ),
  );
}
```

The docs part of the shared setup function, with `nestjs-zod` (drop `cleanupOpenApiDoc` when the project validates with `@Body({ schema })` only):

```ts
import type { INestApplication } from '@nestjs/common';
import { DocumentBuilder, SwaggerModule } from '@nestjs/swagger';
import { cleanupOpenApiDoc } from 'nestjs-zod';

export function configureHttpApp(app: INestApplication, env: { NODE_ENV: string }): void {
  if (env.NODE_ENV !== 'production') {
    const config = new DocumentBuilder().setTitle('API').setVersion('1.0').addBearerAuth().build();
    SwaggerModule.setup('docs', app, () => cleanupOpenApiDoc(SwaggerModule.createDocument(app, config)));
  }
}
```

A controller documents itself from its schemas:

```ts
import { Body, Controller, HttpStatus, Post } from '@nestjs/common';
import { ApiBearerAuth, ApiTags } from '@nestjs/swagger';
import { ApiEnvelope } from '../common/api-envelope.decorator.js';
import { CreateProjectSchema, ProjectSchema, type CreateProject, type Project } from './schemas.js';

@ApiTags('projects')
@ApiBearerAuth()
@Controller('projects')
export class CreateProjectController {
  @Post()
  @ApiEnvelope(HttpStatus.CREATED, ProjectSchema, [
    HttpStatus.BAD_REQUEST,
    HttpStatus.UNAUTHORIZED,
    HttpStatus.CONFLICT,
  ])
  handle(@Body({ schema: CreateProjectSchema }) body: CreateProject): Project {
    return { id: '00000000-0000-4000-8000-000000000000', name: body.name, createdAt: new Date().toISOString() };
  }
}
```

## Example

The database branch of the filter's `render()`, after the coded, validation, throttling, and `HttpException` branches:

```ts
const DATABASE_ERRORS: Partial<Record<string, [HttpStatus, ErrorCode, string]>> = {
  '23505': [HttpStatus.CONFLICT, ErrorCode.CONFLICT, 'The record already exists'],
  '23503': [HttpStatus.CONFLICT, ErrorCode.CONFLICT, 'A related record is missing or still in use'],
};

const sqlState = pgCodeOf(exception);
const known = sqlState === undefined ? undefined : DATABASE_ERRORS[sqlState];
if (known) return { status: known[0], body: errorEnvelope(known[1], known[2]) };
return {
  status: HttpStatus.INTERNAL_SERVER_ERROR,
  body: errorEnvelope(ErrorCode.INTERNAL_ERROR, 'Internal server error'),
};
```

## Verify

An e2e test fetches `/docs-json` with a 200 and checks that the document lists the feature's routes and their documented statuses. E2e tests also cover each success status with exactly three keys; 400 with `details`, 401, 403, 404, 409, and 429; a 500 without internal details; and `data` without private fields.

Adapted in part from [nestjs-best-practices](https://github.com/IsaacHatilima/agent-nestjs-skills/tree/main/skills/nestjs-best-practices) (MIT).
