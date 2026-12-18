---
name: dtos
description: Use when creating or changing a NestJS request DTO, Zod input schema, query or path validation, or partial-update contract, or when deciding what an endpoint returns and how a database row becomes that response.
---

# DTOs

Applies to: `src/**/schemas/*.schema.ts`, `src/**/dto/*.dto.ts`, `src/**/types/*.types.ts`, `src/**/types/*.mapper.ts`. Project guidance and existing conventions win over these defaults.

Register `{ provide: APP_PIPE, useClass: ZodValidationPipe }` from `nestjs-zod` once in `AppModule`, so e2e apps validate the same way. Don't add per-route pipes or class-validator. nestjs-zod 5.6 still declares Nest 10–11 peers; on Nest 12, allow it through the package manager's peer rules.

## Input DTOs

- `schemas/CreateProject.schema.ts` exports `CreateProjectSchema` and its inferred type, `CreateProject`. `dto/CreateProject.dto.ts` derives the class with `createZodDto`. domain-driver writes both (`make:schema`, or `make:action --with-input`).
- Controllers type `@Body()` and `@Query()` with the DTO class. Actions take the inferred type.
- Use `z.strictObject()`, so unknown keys fail with a 400. Plain `z.object()` silently drops them.
- Normalize once, here, as **Input normalisation** below says. Passwords and tokens pass through untouched.
- Query and path values arrive as strings. Use `z.coerce.number()` and `z.stringbool()`, never `z.coerce.boolean()`, which turns `"false"` into `true`. Cap every `limit` with `.max()`.
- Reuse shared field schemas, such as email and password. Cross-field rules go in `.refine()`; checks that need the database belong to the action.

## Input normalisation

The schema gives each field the letter case its kind needs, through the shared builders in `src/common/normalize.ts`; never repeat a transform inline. Decide the kind from what the field holds, not only from its name: a `name` on a person, pet or city is a name, but a project's or a todo's name or title is sentence text.

| Kind | Examples | Builder | Result |
|---|---|---|---|
| Names | People, pets and other animals, countries, cities, companies, places | `name(max)` | `"jack o'neil"` becomes `"Jack O'neil"`, and `"mary-jane smith"` becomes `"Mary-Jane Smith"` |
| Each word capitalised, the rest as typed | Job titles, street addresses | `words(max)` | `"senior DevOps engineer"` becomes `"Senior DevOps Engineer"` |
| Titles and sentence text | Project and todo names and titles, descriptions, bodies | `sentence(max)` | `"clean the house"` becomes `"Clean the house"` |
| Emails, usernames and codes | | `identifier(max)`, then `.pipe(z.email())` for an email | `"Jack@Example.COM"` becomes `"jack@example.com"` |
| Never transformed | Passwords, slugs, URLs, tokens, phone numbers, and any field the user exempts | plain `z.string()` | as typed; trimmed, except passwords |

Every builder trims first. `optional(schema)` turns a blank string into `null` and leaves an omitted field `undefined`, so a partial update still tells them apart.

`name()` lowercases the rest of each word, so correctly typed names change too: `"McDonald"` becomes `"Mcdonald"`, and `"da Silva"` becomes `"Da Silva"`. This is the agreed trade-off, as in the Laravel skills: names are stored consistently, at the cost of internal capitals and lowercase particles. `words()` keeps the rest of each word as typed, and `sentence()` changes only the first character, so `"iPhone case"` becomes `"IPhone case"`. Never use `name()` on sentence text.

`src/common/normalize.ts`:

```ts
import { z } from 'zod';

const lowerRest = (word: string): string => word.charAt(0).toLocaleUpperCase() + word.slice(1).toLocaleLowerCase();

export const name = (max: number) =>
  z.string().trim().min(1).max(max).transform((value) => value.replace(/\p{L}[\p{L}\p{M}'’]*/gu, lowerRest));

export const words = (max: number) =>
  z.string().trim().min(1).max(max).transform((value) =>
    value.replace(/(^|\s)(\p{Ll})/gu, (_, space: string, letter: string) => space + letter.toLocaleUpperCase()),
  );

export const sentence = (max: number) =>
  z.string().trim().min(1).max(max).transform((value) => value.charAt(0).toLocaleUpperCase() + value.slice(1));

export const identifier = (max: number) => z.string().trim().min(1).max(max).toLowerCase();

export const optional = <T extends z.ZodType<string, string>>(schema: T) =>
  z.preprocess(
    (value) => (typeof value === 'string' && value.trim() === '' ? null : value),
    schema.nullable().optional(),
  );
```

## Partial updates

Build the update schema with `.partial()` and a `.refine()` that rejects an empty body. An omitted field stays `undefined`, which Drizzle's `.set()` (and Prisma's `data`) leaves untouched, while `null` clears the column. Allow `.nullable()` only on fields that may be cleared.

## Output DTOs

- Endpoints return an output DTO, never a database row, an input DTO, or `any`. Rows carry columns such as password hashes, and every new column would leak.
- The response schema is `schemas/Project.schema.ts` (`ProjectSchema`), and `types/Project.types.ts` exports its inferred type, `Project`, as domain-driver generates them. Replace the generated placeholder fields with the response's real fields. The same schema documents the route in OpenAPI.
- domain-driver generates input schemas with `z.object()`; change them to `z.strictObject()`.
- `types/Project.mapper.ts` exports the columns the response needs, the record type those columns produce, and a mapper that copies each field. Repositories select or return exactly those columns (see `database`), and the flow's repository calls the mapper.
- Mappers turn dates into ISO strings and never query.

## Example

```ts
// schemas/CreateProject.schema.ts
export const CreateProjectSchema = z.strictObject({ name: sentence(120) }); // a project's name is a title
export type CreateProject = z.infer<typeof CreateProjectSchema>;

// dto/CreateProject.dto.ts
export class CreateProjectDto extends createZodDto(CreateProjectSchema) {}

// schemas/Project.schema.ts
export const ProjectSchema = z.object({
  id: z.uuid(),
  name: z.string(),
  taskCount: z.number().int(),
  createdAt: z.iso.datetime(),
});

// types/Project.types.ts
export type Project = z.infer<typeof ProjectSchema>;

// types/Project.mapper.ts
export const projectColumns = {
  id: projects.id,
  name: projects.name,
  createdAt: projects.createdAt,
};

export type ProjectRecord = Pick<ProjectRow, 'id' | 'name' | 'createdAt'> & { taskCount: number };

export function toProject(project: ProjectRecord): Project {
  return {
    id: project.id,
    name: project.name,
    taskCount: project.taskCount,
    createdAt: project.createdAt.toISOString(),
  };
}
```

`sentence` comes from `src/common/normalize.ts`, `createZodDto` from `nestjs-zod`, and `projects` and `ProjectRow` from the Drizzle schema. A list repository selects `{ ...projectColumns, taskCount: count(tasks.id) }` with a left join and `groupBy(projects.id)`. On Prisma, export a `select` object with `_count`, and type the record as `Prisma.ProjectGetPayload` of it.

## Verify

Schema tests cover each field's normalisation (a name title-cased, a title with its first letter uppercased, an email lowercased, a blank optional field as `null`), rejected unknown keys, coerced query values, and omitted versus `null`. E2e tests check that responses carry no private fields.
