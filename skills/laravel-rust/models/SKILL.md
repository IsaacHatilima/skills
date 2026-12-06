---
name: models
description: "Use when creating or changing a Laravel Rust model, its columns, owner, relationships, scopes, factory, hooks that transform input such as title or sentence case, or a value enum with its stored names, labels, and select options, or when fixing an N+1 query."
---

# Models

Applies to: `src/models/**`, including shared model behaviour in `src/models/concerns/`.

This builds on the official `database-and-models` skill. Read `models.md`, `model-relationships.md` and `factories.md` in the installed docs for the full API.

## What a model file holds

`src/models/<model>.rs` holds the model (followed by its `Hooks` impl when it has one), its value enums and its factory, in that order. Each is re-exported from `src/models/mod.rs` (`pub use blog::{Blog, BlogFactory, BlogSort};`).

The official `database-and-models` and `auth-and-authorization` skills also put the policy in the model file, between the model and the factory. The domain-driven layout the project declares in its `AGENTS.md` overrides that: a feature's policy lives in that feature's `policy.rs`, and moves to `src/policies/` once another feature needs it (see `architecture`).

A model is declarative: columns, relationships, scopes, value enums, and hooks that sanitise and transform its own columns. It never runs a query or a write. Actions do that (see `actions`).

## Columns

- `#[model]` already derives `Clone`, `Debug` and `Serialize`, so don't derive them again.
- Use `Option<T>` for nullable columns, `#[default]` for columns with a database default, `Timestamp` for `timestamps()`, and `laravel::numeric::Decimal` for money. Use `laravel::str::Uuid` for a UUID key or column.
- Every field the model serializes reaches Inertia props and JSON. Mark secrets `#[serde(skip)]`: password hashes, remember tokens, API tokens and two-factor secrets, as the skeleton's `User` already does. If a column is fine for one page but not another, the action returns a `#[derive(Serialize)]` struct for that page instead of the model.
- For a record found by something other than its id, use `#[model(route_key = "slug")]`. The route parameter then binds by that column.

## The owner

A record that belongs to a user has both a `user_id` column and a relation:

```rust
pub user_id: u64,

#[belongs_to]
pub user: BelongsTo<User>,
```

Both are needed. The feature's actions set the owner with `create!(Blog { user: author, ..input })`, which needs the relation. The policy and the owner-scoped queries compare `user_id`. Neither is ever declared on a validation struct, so input can't choose the owner. The migration adds `foreign_id("user_id").constrained().cascade_on_delete()`.

This is the model `domain-driver make:feature blog/Blog -a` generates:

```rust
// src/models/blog.rs
use laravel::model::{BelongsTo, Faker, IntoCreate, create, factory, model};
use laravel::time::Timestamp;

use crate::models::User;

#[model]
pub struct Blog {
    pub id: u64,
    pub user_id: u64,
    pub created_at: Timestamp,
    pub updated_at: Timestamp,

    #[belongs_to]
    pub user: BelongsTo<User>,
}

#[factory(Blog)]
pub struct BlogFactory;

impl BlogFactory {
    fn definition(_fake: &mut Faker) -> impl IntoCreate<Blog> {
        create!(Blog { user: User::factory() })
    }
}
```

## Relationships and loading

- Declare relationships with `#[belongs_to]`, `#[has_many]`, `#[has_one]` or `#[belongs_to_many]`. Laravel Rust never lazy-loads them: an unloaded relationship is left out of the JSON, and its data never reaches the page.
- Actions load what the result needs, never the model. Use `.with(Blog::user)` on a query, `blog.load(Blog::user).await?` on a bound model, and `with_count` instead of loading a relation just to count it.
- Never query inside a loop over records. Load the relation for the whole list with `.with(..)`, or `load` on the `Vec`, so the number of queries doesn't grow with the number of records.
- Loading a relation sends every field the related model serializes. Loading `Blog::user` adds the skeleton `User`'s `id`, `name`, `email`, `email_verified_at` and timestamps, everything except its `#[serde(skip)]` fields, so check that the page's viewer may see them.

## Scopes

A filter that several queries reuse is an associated function returning `db::Condition`, such as `Blog::by(user)` for `Blog::user_id.eq(user.id)`. Give it a name that differs from every column (`is_published`, not `published_at`). A scope that also orders, limits or eager-loads takes and returns `Builder<Self>`, chained with `.scope(..)`. Generated actions filter inline. Add a scope only once a second query repeats the filter.

## Factories

- The factory lives in the model's file. Its `definition` sets every required column that has no database default, so a new column fails to compile until the factory sets it.
- An owner comes from `User::factory()` in the definition. Tests that need a specific owner pass one with `.for_(Blog::user, &user)`, which skips the definition's user.
- Named states are methods on the factory that call `self.state(..)`, such as the skeleton's `UserFactory::unverified`.
- Seeders, when the project has them, live in `database/seeders/` and call factories.

## Value enums

Use an enum for a closed set of values, such as a status, a plan or a sort order. Reuse one that already fits.

- Derive `Clone, Copy, Debug, Serialize, Deserialize, Enum`, plus `PartialEq` for comparisons and `Default` with `#[default]` when a query field falls back to it. Add `#[serde(rename_all = "snake_case")]`.
- The Serde name is the stored value (`"newest"`) and the value a request sends. Renaming a Rust variant without `#[serde(rename = "old_name")]` changes it, and existing rows then fail to load. Changing or removing a stored value is a data migration (see official `database-and-models`). Before removing a variant, check that no row still uses it.
- `label()` gives the wording a person reads, with an exhaustive `match` and plain English literals. Never store the label.
- Add `ALL` and `options()` only when a page renders the choices as a select or a list of links. `options()` returns each value with its label, the handler passes it as a prop, and the page renders each option's `label`. The page never hard-codes the wording or the list of values. Build the pairs with `json!` rather than defining a shared option type.

`BlogSort` isn't generated. It's added for the sort in `validation`:

```rust
// src/models/blog.rs
#[derive(Clone, Copy, Debug, Default, Serialize, Deserialize, Enum)]
#[serde(rename_all = "snake_case")]
pub enum BlogSort {
    #[default]
    Newest,
    Oldest,
}

impl BlogSort {
    pub const ALL: [Self; 2] = [Self::Newest, Self::Oldest];

    pub fn label(self) -> &'static str {
        match self {
            Self::Newest => "Newest first",
            Self::Oldest => "Oldest first",
        }
    }

    pub fn options() -> Vec<Value> {
        Self::ALL
            .into_iter()
            .map(|sort| json!({ "value": sort, "label": sort.label() }))
            .collect()
    }
}
```

The model file imports `Enum` from `laravel::prelude`, `Serialize` and `Deserialize` from `serde`, and `Value` and `json` from `serde_json`. The page receives `[{ "value": "newest", "label": "Newest first" }, ..]`. The handler passes it with `let sorts = BlogSort::options();` and `props! { blogs, sorts }`.

## Input transformation

The model's hooks are where its input is sanitised and transformed before it's stored. Every create and update gets the same treatment whatever the caller: a handler's action, a job, a seeder or a factory. Validation decides what's accepted and `TrimStrings` has already trimmed it (see `validation`); the hooks shape what's saved. Actions never transform these columns themselves.

| Column | Stored as | In the hooks |
|---|---|---|
| Person names, and city, company or place names | Title case: `"jack o'neil"` becomes `"Jack O'neil"` | The `TitleCase` concern and `.title()` |
| Titles and sentence text: todo, note and post titles, note bodies, descriptions | First letter uppercase: `"clean the house"` becomes `"Clean the house"` | The `SentenceCase` concern and `.upper_first()` |
| Slugs, URLs, emails, usernames, codes, passwords, and any field the user exempts | As validated | Nothing |

- Opt in with `#[model(hooks)]` and implement `Hooks`.
- In `creating`, call the concern once per column: `user.title_case(User::name);`, `todo.sentence_case(Todo::title);`, or `todo.sentence_case_optional(Todo::description);` for a nullable column.
- In `updating`, assign once per column: `self.name = self.name.title();`, `self.title = self.title.upper_first();`, `self.description = self.description.as_deref().map(Str::upper_first);`. Don't check `changes.has(..)`: both transforms are idempotent, and a value saved before the rule existed is fixed on the record's next update.
- Hooks run only for single-model writes: `create!`, `create`, `first_or_create`, `update_or_create`, `update!`, `update`, `delete` and `destroy`. Query writes (`update!` or `update` on a query, `update_values`, `insert`, `upsert`) skip them, so a query write of one of these columns calls `.title()` or `.upper_first()` on the value itself.
- Never use `.title()` on sentence text, which would store `"Clean The House"`.

### Names

`Str::title()` uppercases the first letter of each word and lowercases the rest. A word starts after anything that isn't a letter, digit or apostrophe. So `"mary-jane"` becomes `"Mary-Jane"` and `"jack o'neil"` becomes `"Jack O'neil"`. Correctly typed names change too: `"McDonald"` becomes `"Mcdonald"`, `"Ludwig van Beethoven"` becomes `"Ludwig Van Beethoven"`, `"da Silva"` becomes `"Da Silva"`, and `"ÉLODIE"` becomes `"Élodie"`. The user chose this trade-off: names are stored consistently, at the cost of internal capitals and lowercase particles.

```rust
// src/models/user.rs, the model and its hooks; the factory follows
use laravel::auth::{Authenticatable, RememberToken};
use laravel::hash::PasswordHash;
use laravel::model::{Changes, Draft, Faker, Hooks, IntoCreate, create, factory, model};
use laravel::str::Str;
use laravel::time::Timestamp;

use super::concerns::TitleCase;

#[model(hooks)]
#[derive(Authenticatable)]
pub struct User {
    pub id: u64,
    pub name: String,
    pub email: String,
    pub email_verified_at: Option<Timestamp>,
    #[serde(skip)]
    pub password: PasswordHash,
    #[serde(skip)]
    pub remember_token: Option<RememberToken>,
    pub created_at: Timestamp,
    pub updated_at: Timestamp,
}

impl Hooks for User {
    async fn creating(user: &mut Draft<Self>) -> laravel::Result<()> {
        user.title_case(User::name);
        Ok(())
    }

    async fn updating(&mut self, _changes: &Changes<Self>) -> laravel::Result<()> {
        self.name = self.name.title();
        Ok(())
    }
}
```

### Titles and sentence text

`Str::upper_first()` uppercases the first character and leaves the rest as typed, so `"clean the HOUSE"` keeps `"HOUSE"` and `"iPhone case"` becomes `"IPhone case"`. It handles letters outside ASCII (`"élan vital"` becomes `"Élan vital"`), but only the very first character counts: text that starts with a digit or a quote, such as `"3 eggs"` or `"\"urgent\" fix"`, is stored as typed.

```rust
// src/models/todo.rs, the model and its hooks; the factory follows
use laravel::model::{BelongsTo, Changes, Draft, Faker, Hooks, IntoCreate, create, factory, model};
use laravel::str::Str;
use laravel::time::Timestamp;

use super::concerns::SentenceCase;
use crate::models::User;

#[model(hooks)]
pub struct Todo {
    pub id: u64,
    pub user_id: u64,
    pub title: String,
    pub description: Option<String>,
    pub created_at: Timestamp,
    pub updated_at: Timestamp,

    #[belongs_to]
    pub user: BelongsTo<User>,
}

impl Hooks for Todo {
    async fn creating(todo: &mut Draft<Self>) -> laravel::Result<()> {
        todo.sentence_case(Todo::title);
        todo.sentence_case_optional(Todo::description);
        Ok(())
    }

    async fn updating(&mut self, _changes: &Changes<Self>) -> laravel::Result<()> {
        self.title = self.title.upper_first();
        self.description = self.description.as_deref().map(Str::upper_first);
        Ok(())
    }
}
```

### The concerns

Each transform is a concern in `src/models/concerns/`, one file per behaviour, as a `pub(crate)` trait that every model can use (see `architecture`):

```rust
// src/models/concerns/title_case.rs
use laravel::model::{Column, Draft};
use laravel::str::Str;

pub(crate) trait TitleCase<M> {
    fn title_case(&mut self, column: Column<M, String>);
}

impl<M> TitleCase<M> for Draft<M> {
    fn title_case(&mut self, column: Column<M, String>) {
        if let Some(value) = self.get(column).map(|value| value.title()) {
            self.set(column, value);
        }
    }
}
```

```rust
// src/models/concerns/sentence_case.rs
use laravel::model::{Column, Draft};
use laravel::str::Str;

pub(crate) trait SentenceCase<M> {
    fn sentence_case(&mut self, column: Column<M, String>);
    fn sentence_case_optional(&mut self, column: Column<M, Option<String>>);
}

impl<M> SentenceCase<M> for Draft<M> {
    fn sentence_case(&mut self, column: Column<M, String>) {
        if let Some(value) = self.get(column).map(|value| value.upper_first()) {
            self.set(column, value);
        }
    }

    fn sentence_case_optional(&mut self, column: Column<M, Option<String>>) {
        if let Some(Some(value)) = self.get(column).map(|value| value.as_deref().map(Str::upper_first)) {
            self.set(column, Some(value));
        }
    }
}
```

```rust
// src/models/concerns/mod.rs
mod sentence_case;
mod title_case;

pub(crate) use sentence_case::SentenceCase;
pub(crate) use title_case::TitleCase;
```

`src/models/mod.rs` declares it with `mod concerns;`, private to the models module.

## Verify

- `cargo build` catches a factory or `create!` that misses a required column, and a typed query on a column that doesn't exist.
- Feature tests check that secret columns are absent from the props and JSON, that loaded relations appear only where intended, and that an enum's stored value round-trips.
- For a list page, read the action: the loads happen once for the whole list, and no query runs inside a loop.
