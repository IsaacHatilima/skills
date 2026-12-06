---
name: architecture
description: "Use when placing new Laravel Rust behaviour, starting a feature, naming a module, function or type, planning a refactor, or reviewing where authorization, validation, queries, and responses belong."
---

# Architecture

Applies to: `src/**`, `database/migrations/**` and `resources/js/pages/**`. Project guidance (`AGENTS.md`, `CLAUDE.md`) and existing conventions win over these defaults.

This builds on the official `writing-laravel-rust-apps` skill, whose "Where Things Live" table places everything this skill doesn't mention: jobs, mail, events, console commands and so on.

For features, this skill uses the domain-driven layout. `domain-driver make:feature` declares it in the project's `AGENTS.md`, in a block between `<!-- domain-driver:start -->` and `<!-- domain-driver:end -->`. That layout overrides the placement in the official skills:
- "Where Things Live" in `writing-laravel-rust-apps`;
- `auth-and-authorization` and `database-and-models`, which put a model's policy in the model file;
- `validation-and-input` and `inertia-frontend`.

A feature's policy, input structs and actions live in its handler folder, and its pages have their own helper folders. Everything else those skills say still applies. If the project's `AGENTS.md` has no such block and you aren't running `make:feature`, follow the official placement and the project's own conventions instead.

## Boundaries

| Concern | Lives in | Skill |
|---|---|---|
| Routes and middleware groups | `src/routes/web.rs` or `api.rs` | `handlers` |
| Who may submit a request, its rules and casing | The handler's validation struct, `validation/<op>_validation.rs` | `validation` |
| Who may act on a record | The feature's `policy.rs` | `policies` |
| Business decisions, queries, writes, transactions and output shape | The handler's action, `actions/<op>_action.rs` | `actions` |
| HTTP arguments, authorizing a GET, and the response | `handler.rs` | `handlers` |
| Columns, owner, relationships, factories and value enums | `src/models/<model>.rs` | `models` |
| Schema | `database/migrations/<timestamp>_<name>.rs`, forward-only | `migrations` |
| Pages, their components, hooks and types | `resources/js/pages/<Feature>/`, such as `Blog/` | official `inertia-frontend` |
| Background work | A job in `src/jobs/` that calls an action | `jobs` |
| Settings and environment variables | A section in `src/config/` | the docs' `configuration.md` |

A request flows through the route's middleware (`Authenticate`) and then route model binding. Next, the validation struct authorizes and validates the input, and the handler authorizes the GET requests that a struct can't. The handler calls its action, which queries and writes, and then the handler turns the result into a page, redirect or JSON. Web, API, job and console callers reuse the same actions, and handlers never query.

## The feature folder

Start every CRUD resource with `domain-driver make:feature <feature>/<Entity>` when the project has it; otherwise lay out the same folder by hand. Either way, extend the files rather than restructuring them.

The skills write the command as `domain-driver`, as if it were on `PATH`. The project or factory configuration may give it as `node <path>/dist/index.js` instead; use that form when it does, and check the configuration before reporting `command not found`.

| Command | Writes |
|---|---|
| `make:feature blog/Blog` | The handler folder and the pages, for a model that already exists with a `user_id` column and a `#[belongs_to] user` relation |
| `make:feature blog/Blog -a` | The same, plus the model with its owner and factory, and the migration |
| `make:feature blog/Blog -r` | The handler folder only, with no pages (they already exist or come later) |

```text
src/http/handlers/blog/
  mod.rs          pub use handler::{destroy, index, show, store, update};
  handler.rs      index, show, store, update, destroy: each calls its own action
  policy.rs       BlogPolicy, visible only inside the feature
  actions/        create, list, get, update and delete actions, one file each
  validation/     CreateBlog, ListBlogs, GetBlog, UpdateBlog, DeleteBlog, one file each
src/models/blog.rs                                  with -a
database/migrations/<timestamp>_create_blogs_table.rs   with -a
resources/js/pages/Blog/                            without -r: Index.tsx, Show.tsx, components/, hooks/, types/blog.ts
AGENTS.md                                           the domain-driven layout block
```

The generator registers `pub mod blog;` and, with `-a`, the model's `mod` and `pub use`. It also writes the layout block into `AGENTS.md`. It adds the block when it's missing, updates it when its text has changed, and never touches anything outside the markers. Finally, it prints the `resource!(blog)` line and its imports for you to add inside the `Authenticate` group in `src/routes/web.rs`.

The page folder is named after the feature, not the entity, in PascalCase. The official `inertia-frontend` names it after the resource the same way: `Posts/Index` for a `Post` model. `make:feature notes/Note` writes `resources/js/pages/Notes/`, rendered as `"Notes/Index"`, with its types in `Notes/types/notes.ts`, which is named after the feature in kebab-case and exports `Note`. The `components/`, `hooks/` and `types/` folders inside the page folder are an addition to `inertia-frontend`, which keeps shared types in `resources/js/types/` and single-page types in the page file. The `AGENTS.md` block declares them.

Every handler has its own validation struct and its own action, even while they're empty or only return the bound model. The `AGENTS.md` block declares this fixed layer, so a review judges what's inside each file, not whether the file should exist. The official `writing-laravel-rust-apps` skill keeps input structs at the top of the handler file, and extracts an action only when it's reused or would make a handler noisy.

Login and register are features too. Generate them with `make:feature login/Login` and `make:feature register/Register`, then keep, rewrite or delete the generated files as `handlers` lists under "Login and register". Code that isn't a page, such as a webhook, stays a module file in `src/http/handlers/`.

## Moving code out of a feature

Everything starts inside its feature. Move a piece out in the same change that gives it a second caller, and update every import. Don't leave a re-export behind in the old place.

| Piece | Moves to, once something else needs it |
|---|---|
| An action | `src/actions/<domain>.rs`, declared in `src/actions/mod.rs`, with the noun dropped from its name (`actions::blogs::publish`) |
| The policy | `src/policies/<model>.rs`, with `pub mod policies;` in `src/lib.rs` and a re-export in `src/policies/mod.rs`. Make the struct and its methods `pub`, since `pub(super)` only reached the feature |
| A page component or hook | `resources/js/components/` or `resources/js/hooks/` |
| A custom validation rule | `src/rules.rs` or `src/rules/` |
| A model helper | `src/models/concerns/<behaviour>.rs`, as a `pub(crate)` trait, one file per behaviour, re-exported from `src/models/concerns/mod.rs` |

Shared code stays with its domain: model behaviour in `src/models/concerns/`, actions in `src/actions/`, policies in `src/policies/`. Never create a top-level `src/traits/`, `src/concerns/` or `src/helpers/`. A behaviour written to be shared by every model, such as the `TitleCase` and `SentenceCase` input transforms, starts in `src/models/concerns/`.

"Something else" means another feature, an API module, a nested resource, a job or a console command. A validation struct belongs to its handler and is never shared; a second handler gets its own struct. Value enums, such as a sort order, live with their model from the start.

## Naming

| Thing | Name, for `make:feature blog-post/BlogPost` |
|---|---|
| Handler module | `blog_post`, which serves `/blog-post` and `/blog-post/{blog_post}` |
| Route parameter | `blog_post`, the singular of the module name, as in `route("blog_post")` |
| Model and table | `BlogPost`, `blog_posts` |
| Validation structs | `CreateBlogPost`, `ListBlogPosts`, `GetBlogPost`, `UpdateBlogPost`, `DeleteBlogPost` |
| Feature actions | `create_blog_post`, `list_blog_posts`, `get_blog_post`, `update_blog_post`, `delete_blog_post` |
| Policy | `BlogPostPolicy` |
| Pages, named after the feature | `resources/js/pages/BlogPost/`, rendered as `"BlogPost/Index"` and `"BlogPost/Show"`, with types in `BlogPost/types/blog-post.ts` |

The model and its table, the validation structs, the actions and the policy take the entity's name. The module, the route and its parameter, and the pages and their types file take the feature's. So `make:feature notes/Note` gives the module `notes`, the route parameter `note`, the model `Note`, the actions `create_note` and `list_notes`, and the pages `Notes/` with `Notes/types/notes.ts`.

Types are domain nouns with no layer suffix: `Blog`, `BlogSort`, `PostPublished`. The framework's `…Policy` and `…Factory` names are the exceptions. Functions are verbs, and checks start with `is_`, `has_` or `can_`.

## Rules

- Only framework lookups run outside actions: route model binding, the `unique` and `exists` rules, the session user, `auth.attempt` checking a login, and policy checks on records that are already loaded. Every other query, including one a policy decision would need, goes through an action. This is part of the domain-driven layout; the official `writing-laravel-rust-apps` lets a handler run a simple model operation itself.
- Read environment variables only through a section in `src/config/`: `Section<Stripe>` in a handler, or `laravel::config().section::<Stripe>()` elsewhere. Never call `std::env` in a handler or action.
- User-facing strings are plain literals, because Laravel Rust has no translation layer. Don't build one.
- New work follows these boundaries. Fix unrelated legacy violations in separate changes.

## Workflow

1. Trace the change: its routes, who may call them, the input, the queries and writes, the output, and the response. Look for other callers, such as an API module, a job or a command, that should share the operation.
2. For a new CRUD resource, run `make:feature` first. Otherwise, place each piece using the boundaries table, and open only the skills for the concerns that change.
3. Before writing code, check four things:
   - the validation struct's fields match the model's columns that it `fills`;
   - each action's signature and return type fit their callers;
   - the page's TypeScript types match what Rust serializes (snake_case fields, and `blogs.data` for a paginator);
   - the route parameter matches the policy's `route("..")`.
4. Verify with the project's own commands: `cargo fmt --check`, `cargo clippy --all-targets`, `cargo test` and `npm run check`. Report what's still unverified.
