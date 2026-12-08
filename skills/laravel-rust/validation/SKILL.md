---
name: validation
description: "Use when adding or changing a Laravel Rust input or query struct, its validation rules, who may submit it, or query parameters such as filters, sorting, and pagination."
---

# Validation

Applies to: `#[laravel::input]` and `#[laravel::query]` structs in `src/http/handlers/**` (in `validation/<op>_validation.rs` for the feature-folder layout), and custom rules in `src/rules.rs` or `src/rules/`.

This builds on the official `validation-and-input` skill. For the full rule catalog, nested and list validation, and the custom rule API, read `validation.md` and `requests.md` in the installed docs.

In a feature folder, the structs live in `validation/<op>_validation.rs`. This is the domain-driven layout the project declares in its `AGENTS.md` (see `architecture`), and it overrides the official examples, which put the structs at the top of the handler file.

## One struct per handler

- In the feature-folder layout (see `handlers`), every handler gets its own struct, even before it has fields. The struct is where the endpoint's input and authorization go, so it stays even while empty:

  | Handler | Struct | Kind | File |
  |---|---|---|---|
  | `index` | `ListBlogs` | `#[laravel::query]`, extracted with `Query<T>` | `validation/list_validation.rs` |
  | `show` | `GetBlog` | `#[laravel::query]` | `validation/get_validation.rs` |
  | `store` | `CreateBlog` | `#[laravel::input]`, extracted with `Valid<T>` | `validation/create_validation.rs` |
  | `update` | `UpdateBlog` | `#[laravel::input]` | `validation/update_validation.rs` |
  | `destroy` | `DeleteBlog` | `#[laravel::input]` | `validation/delete_validation.rs` |

- `validation/mod.rs` re-exports each struct with `pub(super) use`. Struct fields are `pub(in super::super)`, so the feature's actions can read them from their sibling module.
- Login and register are the exceptions. They keep one struct each, for the form they accept: `Login` in `login/validation/login_validation.rs` and `Registration` in `register/validation/register_validation.rs`. Their form pages and logout take no input, so they have no struct (see "Login and register" in `handlers`).
- In a module file, the structs sit at the top of the file with private fields.
- Never use Axum's `Form`, `Json` or `Query`.

## Rules

- A struct only declares who may submit it, its rules and its casing transforms. It doesn't write data, build responses, or run queries other than its rules' own (`unique`, `exists`, custom rules).
- Every body struct declares who may submit it. Without one, it doesn't compile.
  - `#[validate(anyone)]` for guest forms such as login, registration and contact.
  - `#[validate(authenticated)]` for creating a record the actor will own, and for forms about the actor's own data, such as a profile or password.
  - `#[validate(authorize(BlogPolicy::update, route("blog")))]` when the request changes an existing record, and `authorize(BlogPolicy::create)` when not every signed-in user may create. The policy is imported as `super::super::policy::BlogPolicy`. See `policies` for the abilities, `route("..")` names and 404s.
  - `impl ValidatesRequest` with your own `authorize` only when no policy can express the decision. Any lookup it needs goes through an action.
  - A query struct can't declare any of these. `#[laravel::query]` with `authorize` fails with "query structs don't use form authorization or form names", so `show` and `edit` authorize in the handler (see `policies`).
- Declare rules for every accepted field, nested key and list item. The field types already check the value's type, so there are no `string` or `integer` rules.
  - Choose types so that leaving a field out and sending `null` mean what the contract says:
    - `T` with `required` for a field that must be filled in.
    - `Option<T>` for a field that may be empty.
    - `Sometimes<T>` or `Sometimes<Option<T>>` for PATCH requests and partial Inertia forms, where a missing field keeps the current value.
    - `#[serde(default)]` on checkboxes that browsers leave out.
  - Add `fills = Blog` (`#[laravel::input(fills = Blog)]`) when the struct's fields are columns, so `create!(Blog { ..input })` writes only the declared fields. Never declare owner, tenant or team columns on it; the action sets those from the actor.
  - Password fields are `laravel::hash::Password`, never `String`. Put `password`, which applies the app's `PasswordRule` set in `src/app.rs`, on the new password. Confirm it with a `password_confirmation: Password` field marked `required, same(password)`, so a mismatch is reported on the confirmation input, not under the password. A weak password and a mismatch then show on their own fields, independently. This goes further than the official examples, which use `confirmed` on `password` and so put the mismatch error there ("The password field confirmation does not match."). Add `current_password` on forms that change credentials.
  - Use enums deriving `Enum` for fixed choices, `Newtype` wrappers for IDs, `laravel::numeric::Decimal` for money, and `UploadedFile` with file rules for uploads.
  - Normalise input by field kind:

    | Field | Treatment | Where |
    |---|---|---|
    | Every string | Trimmed of leading and trailing whitespace and NULs. An empty result becomes `null`, so `required` fails on `"   "` | The global `TrimStrings` and `ConvertEmptyStringsToNull` middleware |
    | Passwords (`password`, `password_confirmation`, `current_password`) | Never trimmed or transformed, so `" secret "` stays `" secret "` | `TrimStrings` skips them |
    | Emails, usernames and codes | Lowercased, so the `unique` check and the stored value agree | `#[transform(lowercase)]` on the field |
    | Proper nouns: person names, and city, company or place names | Title case, so `"jack "` is stored as `"Jack"` | The model's `creating` and `updating` hooks, with the `TitleCase` concern (see `models`) |
    | Titles and free text: todo, note and post titles, bodies, descriptions | First letter uppercase, so `"clean the house"` is stored as `"Clean the house"` | The model's `creating` and `updating` hooks, with the `SentenceCase` concern (see `models`) |
    | Slugs, URLs, and fields the user exempts | Only trimmed, or not even that when exempt | Nothing more |

  - Never trim by hand in a handler or action, and never remove `TrimStrings` or `replace` it without keeping the trim.
  - Exempt a field from trimming only when the user explicitly asks to keep its leading or trailing whitespace, such as a signature or a code snippet. Never exempt titles or ordinary free text. `middleware.replace(TrimStrings::except(["signature"]))` still skips the password fields, but it matches by field name across the whole app: every `signature` field, in any feature or API, goes untrimmed from then on.
  - An exempt field keeps its blank check in the struct's rules, never as a `trim()` in the action. `required`, `required_without` and the other presence rules already treat a value of only spaces, tabs, newlines and NULs as blank. Write a custom `ValidationRule` only for a wider contract, such as Unicode whitespace.
  - `#[transform(..)]` takes only `lowercase` or `uppercase`, one per field. There's no title-case or sentence-case transform, which is why the model's hooks transform names, titles and free text. Passwords, emails, usernames, codes, slugs, URLs and exempt fields are never given either case.
  - Put `bail` before database rules, so invalid input never reaches a query: `bail, required, email, unique(User::email)`. The `email` rule already limits an address to 254 bytes, so don't add a `max_length` it would make unreachable.
  - On updates, ignore the current record through the route or the session, never through a submitted ID: `unique(Blog::slug, ignore = route("blog"))`, `unique(User::email, ignore = user)`.
  - Filter `exists` and `unique` to rows the caller may use: `exists(Label::id, filter = Label::project_id.eq(route::<Project>("project")))`.
  - For lists, put `bail, max_items(n)` before `each(exists(..))`, which runs one query per item.
- Query structs:
  - Fields with a fallback (`Option<T>`, `#[default]`, `#[default = 1]`) drop bad values instead of failing the page.
  - Don't declare `page`. `paginate` reads `?page` from the request itself (see `actions`). This is an addition to `validation-and-input`, whose `PostFilters` example declares a `page` field.
  - A user-chosen sort is an enum. The enum is the allowlist, and the action maps each variant to a column. Because filters are named fields, unknown keys are ignored.
  - Limit search text with `max_length`. Query structs derive `Serialize` (from `serde`, which the prelude doesn't export), so the action can keep them in the paginator's links with `.appends(&filters)` (see `actions`). The generated `ListBlogs` already does.
- Rules that depend on the request, such as the actor's plan or a bound record's stock, go in `ValidatesRequest::rules`. Those rules are added to the field rules. `request.model("product")` loads the route's record once per request.
- Comparisons the rules can express stay on the struct: `after(starts_on)`, `same(password)`, and conditional rules. Give a conditional rule its own message when the default names another field or a flag the user never sees:
  - At least one of two optional fields: `#[validate(required_without(body).message("Give the note a title or a body."))]` on `title`. The default reads "…when body is not present".
  - Required only when publishing through a flag: `#[validate(required_if_accepted(publish).message("The :attribute field is required."))]` on each field publishing needs. The default reads "…when publish is accepted".
- Checks that need business state, such as overlapping bookings, run in the action after validation and fail with `invalid!(field => "..")`. The user sees those failures just like rule failures.
- Custom rules implement `ValidationRule`. A rule used by one struct stays in that struct's file (in a feature folder, that file stands in for the official skill's "handler file"). A rule used by two or more goes in `src/rules.rs` or `src/rules/`. A rule that queries comes after cheaper rules and `bail`, and returns database errors with `?`.
- Give each failure its own message. A hostname rule, for example, says separately that the name is too long, that one label is too long, that it includes a scheme, port or path, or that it's reserved. It never uses one generic message for several conditions.
- To change wording:
  - `label = "email address"` renames the field in every message.
  - `.message("..")` replaces one rule's message. It takes a string literal, not a constant.
  - `invalid = ".."` replaces the message shown when the value doesn't fit the field's type.

  Don't build error responses by hand. Laravel redirects browser forms back with the errors and old input, and answers API clients with a 422 JSON response. For a page with several forms, scope their errors with `#[validate(anyone, form = "login")]`.

## Generated structs

These are the `blog` feature's structs as `domain-driver make:feature blog/Blog -a` generates them. Creating needs only a signed-in user, because the action makes them the owner. Updating and deleting run the feature's `BlogPolicy` against the `{blog}` in the URL before validation, so another user gets a 403, not validation errors.

```rust
// src/http/handlers/blog/validation/create_validation.rs
use crate::models::Blog;

#[laravel::input(fills = Blog)]
#[validate(authenticated)]
pub struct CreateBlog {}
```

```rust
// src/http/handlers/blog/validation/update_validation.rs
use crate::models::Blog;

use super::super::policy::BlogPolicy;

#[laravel::input(fills = Blog)]
#[validate(authorize(BlogPolicy::update, route("blog")))]
pub struct UpdateBlog {}
```

```rust
// src/http/handlers/blog/validation/delete_validation.rs
use super::super::policy::BlogPolicy;

#[laravel::input]
#[validate(authorize(BlogPolicy::delete, route("blog")))]
pub struct DeleteBlog {}
```

```rust
// src/http/handlers/blog/validation/list_validation.rs
use serde::Serialize;

// Serialize lets appends keep these filters in the paginator's links...
#[laravel::query]
#[derive(Serialize)]
pub struct ListBlogs {}
```

```rust
// src/http/handlers/blog/validation/get_validation.rs
#[laravel::query]
pub struct GetBlog {}
```

## Adding a sort

`/blog?sort=oldest` lists the oldest first, and `/blog?sort=bogus` falls back to `BlogSort::Newest` instead of failing the page. The enum lives in `src/models/blog.rs` with the model, where `database-and-models` puts model-specific enums. `list_blogs` maps it to columns (see `actions`). This adds one field to the generated `ListBlogs`. It keeps `#[derive(Serialize)]`, so `?sort=oldest` stays in the page links; a bad value is replaced by the default there too.

```rust
// src/http/handlers/blog/validation/list_validation.rs
use serde::Serialize;

use crate::models::BlogSort;

// Serialize lets appends keep these filters in the paginator's links...
#[laravel::query]
#[derive(Serialize)]
pub struct ListBlogs {
    #[default]
    pub(in super::super) sort: BlogSort,
}
```

```rust
// src/models/blog.rs
#[derive(Clone, Copy, Debug, Default, Serialize, Deserialize, Enum)]
#[serde(rename_all = "snake_case")]
pub enum BlogSort {
    #[default]
    Newest,
    Oldest,
}
```

`src/models/blog.rs` imports `Enum` from `laravel::prelude` and `Serialize` and `Deserialize` from `serde`.

## Guest forms

These are the login and register forms. Both are `#[validate(anyone)]` and lowercase the email, so `Taylor@Example.com` and `taylor@example.com` are the same account for both `unique` and `attempt`. Their fields are `pub(in super::super)`, so the handler and register's action can read them.

```rust
// src/http/handlers/login/validation/login_validation.rs
use laravel::hash::Password;

#[laravel::input]
#[validate(anyone)]
pub struct Login {
    #[transform(lowercase)]
    #[validate(required, email)]
    pub(in super::super) email: String,
    #[validate(required)]
    pub(in super::super) password: Password,
    #[serde(default)]
    pub(in super::super) remember: bool,
}
```

`Login`'s password is only `required`. Checking it against the strength rule would tell an attacker which passwords can't exist. A browser leaves out an unchecked "remember me" box, so `remember` defaults to `false`.

```rust
// src/http/handlers/register/validation/register_validation.rs
use laravel::hash::Password;

use crate::models::User;

#[laravel::input]
#[validate(anyone)]
pub struct Registration {
    #[validate(required, max_length(255))]
    pub(in super::super) name: String,
    #[transform(lowercase)]
    #[validate(bail, required, email, unique(User::email))]
    pub(in super::super) email: String,
    #[validate(required, password)]
    pub(in super::super) password: Password,
    #[validate(required, same(password))]
    pub(in super::super) password_confirmation: Password,
}
```

`Registration` differs from the starter kit's struct in these ways:

- It adds `#[transform(lowercase)]`.
- It puts `bail` before `unique`, so an email that's malformed or longer than the `email` rule's 254 bytes never queries the database.
- The confirmation is its own field with `same(password)` instead of `confirmed` on `password`, so a mismatch errors on `password_confirmation` ("The password confirmation field must match password.") and a weak password errors on `password`. The field is never read after validation; it exists to carry the rule and its error.
- `name` has no transform. `TrimStrings` trims it, and `User`'s hooks title-case it, because `#[transform]` can't (see `models`).
- It keeps `unique`'s default message, "The email has already been taken.". `register_user` repeats it for the race the rule can't catch (see `actions`).

```rust
// src/http/handlers/register/validation/mod.rs
mod register_validation;

pub(super) use register_validation::Registration;
```

## Verify

Feature tests (`#[laravel::test]`) use the test client's validation assertions to cover:

- guests, the owner, and another user, on every handler;
- the declared `anyone`, `authenticated` or policy path;
- each rule's failure, and a missing field versus `null` (`Option` and `Sometimes`);
- each message of a rule that has several;
- `#[transform(..)]` reaching both the `unique` check and the stored value, and trimmed, title-cased or sentence-cased fields stored as the table above says;
- an invalid sort or filter value falling back to its default instead of failing;
- a database rule that doesn't run when `bail` already stopped its field.
