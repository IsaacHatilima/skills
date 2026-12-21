---
name: validation
description: "Use when adding or changing a Laravel Rust input or query struct, its validation rules, who may submit it, or query parameters such as filters, sorting, and pagination."
---

# Validation

Applies to: `#[laravel::input]` and `#[laravel::query]` structs in `src/http/validations/<domain>/<operation>_validation.rs`, and custom rules in `src/rules.rs` or `src/rules/`.

This builds on the official `validation-and-input` skill. Read `validation.md` and `requests.md` in the installed docs for the full rule catalog, nested validation and custom rules.

## One type per input contract

- Put each form or query in its domain's validations directory. Use `pub struct` for the input type and `pub(crate)` for fields that an action or handler needs. Fields used only by validation can stay private. Declare the module and re-export the type in `mod.rs`.
- Extract the form as `Valid(input): Valid<T>` or the filters as `Query(filters): Query<T>`. Pass the inner struct by reference to the HTTP action, including a one-field form. With `ValidRequest<T>`, call `into_parts()` and extract any independent context in the handler (see `handlers`).
- Add a struct when the endpoint has input, query parameters or a request authorization rule. Skip empty structs for simple page renders, logout and requests that only need a bound model. A session-only form may need validation without an action.
- Use Laravel's extractors so validation failures use its error responses.

## Rules

- A struct only declares who may submit it, its rules and its casing transforms. It doesn't write data, build responses, or run queries other than its rules' own (`unique`, `exists`, custom rules).
- Every body struct declares who may submit it. Without one, it doesn't compile.
  - `#[validate(anyone)]` for guest forms such as login, registration and contact.
  - `#[validate(authenticated)]` for creating a record the actor will own, and for forms about the actor's own data, such as a profile or password.
  - `#[validate(authorize(BlogPolicy::update, route("blog")))]` when the request changes an existing record, and `authorize(BlogPolicy::create)` when not every signed-in user may create. Import the policy from `crate::models::BlogPolicy`. See `policies` for the abilities, `route("..")` names and 404s.
  - `impl ValidatesRequest` with your own `authorize` only when no policy can express the decision. Any lookup it needs goes through an action.
  - A query struct can't declare any of these. `#[laravel::query]` with `authorize` fails with "query structs don't use form authorization or form names", so `show` and `edit` authorize in the handler (see `policies`).
- Declare rules for every accepted field, nested key and list item. The field types already check the value's type, so there are no `string` or `integer` rules.
  - Choose types so that leaving a field out and sending `null` mean what the contract says:
    - `T` with `required` for a field that must be filled in.
    - `Option<T>` for a field that may be empty.
    - `Sometimes<T>` or `Sometimes<Option<T>>` for PATCH requests and partial Inertia forms, where a missing field keeps the current value.
    - `#[serde(default)]` on checkboxes that browsers leave out.
  - Use plain `#[laravel::input]`. The struct describes what the user submits. The action maps each permitted column explicitly, including when field and column names match. Keep owner, tenant, team and other privileged columns out of the input. Confirmation fields can be validated without being stored.
  - Password fields are `laravel::hash::Password`, never `String`. Put `password`, which applies the app's `PasswordRule` set in `src/app.rs`, on the new password. Confirm it with a `password_confirmation: Password` field marked `required, same(password)`, so a mismatch is reported on the confirmation input, not under the password. A weak password and a mismatch then show on their own fields, independently. This goes further than the official examples, which use `confirmed` on `password` and so put the mismatch error there ("The password field confirmation does not match."). Add `current_password` on forms that change credentials.
  - Use enums deriving `Enum` for fixed choices, `Newtype` wrappers for IDs, `laravel::numeric::Decimal` for money, and `UploadedFile` with file rules for uploads.
  - Normalise input by field kind:

    | Field | Treatment | Where |
    |---|---|---|
    | Every string | Trimmed of leading and trailing whitespace and NULs. An empty result becomes `null`, so `required` fails on `"   "` | The global `TrimStrings` and `ConvertEmptyStringsToNull` middleware |
    | Passwords (`password`, `password_confirmation`, `current_password`) | Never trimmed or transformed, so `" secret "` stays `" secret "` | `TrimStrings` skips them |
    | Emails, usernames and codes | Lowercased, so the `unique` check and the stored value agree | `#[transform(lowercase)]` on the field |
    | Proper nouns: person names, and city, company or place names | Title case, so `"jack "` is stored as `"Jack"` | The model's `creating` and `updating` hooks, using `.title()` (see `models`) |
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
  - Limit search text with `max_length`. Query structs derive `Serialize` (from `serde`, which the prelude doesn't export), so the action can keep them in the paginator's links with `.appends(filters)` when it receives `filters: &ListBlogs` (see `actions`).
- Rules that depend on the request, such as the actor's plan or a bound record's stock, go in `ValidatesRequest::rules`. Those rules are added to the field rules. `request.model("product")` loads the route's record once per request.
- Comparisons the rules can express stay on the struct: `after(starts_on)`, `same(password)`, and conditional rules. Give a conditional rule its own message when the default names another field or a flag the user never sees:
  - At least one of two optional fields: `#[validate(required_without(body).message("Give the note a title or a body."))]` on `title`. The default reads "…when body is not present".
  - Required only when publishing through a flag: `#[validate(required_if_accepted(publish).message("The :attribute field is required."))]` on each field publishing needs. The default reads "…when publish is accepted".
- Checks that need business state, such as overlapping bookings, run in the action after validation and fail with `invalid!(field => "..")`. The user sees those failures just like rule failures.
- Custom rules implement `ValidationRule`. A rule used by one struct stays in that struct's file. A rule used by two or more goes in `src/rules.rs` or `src/rules/`. A rule that queries comes after cheaper rules and `bail`, and returns database errors with `?`.
- Give each failure its own message. A hostname rule, for example, says separately that the name is too long, that one label is too long, that it includes a scheme, port or path, or that it's reserved. It never uses one generic message for several conditions.
- To change wording:
  - `label = "email address"` renames the field in every message.
  - `.message("..")` replaces one rule's message. It takes a string literal, not a constant.
  - `invalid = ".."` replaces the message shown when the value doesn't fit the field's type.

  Don't build error responses by hand. Laravel redirects browser forms back with the errors and old input, and answers API clients with a 422 JSON response. For a page with several forms, scope their errors with `#[validate(anyone, form = "login")]`.

## Auth forms

The login and registration forms are guest-accessible. Both normalize email before credential lookup or uniqueness checking. Password strength applies when choosing a new password. Checking an existing password only requires the submitted value.

```rust
// src/http/validations/auth/login_validation.rs
use laravel::hash::Password;

#[laravel::input]
#[validate(anyone)]
pub struct Login {
    #[transform(lowercase)]
    #[validate(required, email)]
    pub(crate) email: String,
    #[validate(required)]
    pub(crate) password: Password,
    #[serde(default)]
    pub(crate) remember: bool,
}
```

An unchecked checkbox is absent, so `remember` defaults to `false`. The handler uses it for the session after `verify_login(&auth, request.ip(), &input)` succeeds.

```rust
// src/http/validations/auth/register_validation.rs
use laravel::hash::Password;

use crate::models::User;
use crate::rules::UncompromisedPassword;

#[laravel::input]
#[validate(anyone)]
pub struct Registration {
    #[validate(required, min_length(2), max_length(255))]
    pub(crate) first_name: String,
    #[validate(required, min_length(2), max_length(255))]
    pub(crate) last_name: String,
    #[transform(lowercase)]
    #[validate(bail, required, email, unique(User::email))]
    pub(crate) email: String,
    #[validate(bail, required, password, UncompromisedPassword)]
    pub(crate) password: Password,
    #[validate(required, same(password))]
    pub(crate) password_confirmation: Password,
}
```

This registration example uses a project-defined `UncompromisedPassword` rule from `src/rules.rs` alongside the app's `PasswordRule`. Use the actual rules configured for the project. The action maps email and password to `User` and the names to `Profile`. The confirmation field only carries the rule and any mismatch error. Keep the `unique` message in sync with the database race handled by `register_user`.

```rust
// src/http/validations/auth/update_profile_validation.rs
#[laravel::input]
#[validate(authenticated)]
pub struct UpdateProfile {
    #[validate(required, min_length(2), max_length(255))]
    pub(crate) first_name: String,
    #[validate(required, min_length(2), max_length(255))]
    pub(crate) last_name: String,
    #[validate(max_length(1000))]
    pub(crate) address: Option<String>,
}
```

```rust
// src/http/validations/auth/forgot_password_validation.rs
#[laravel::input]
#[validate(anyone)]
pub struct ForgotPassword {
    #[transform(lowercase)]
    #[validate(required, email)]
    pub(crate) email: String,
}
```

Even this single-field form goes to `request_password_reset(&passwords, &input)`. The email access belongs inside the action.

```rust
// src/http/validations/auth/confirm_password_validation.rs
use laravel::hash::Password;

#[laravel::input]
#[validate(authenticated)]
pub struct ConfirmPassword {
    #[validate(required, current_password)]
    password: Password,
}
```

The framework validates the current password. The handler can accept `_: Valid<ConfirmPassword>` and set the confirmation expiry in the session.

```rust
// src/http/validations/auth/mod.rs (relevant entries)
mod confirm_password_validation;
mod forgot_password_validation;
mod login_validation;
mod register_validation;
mod update_profile_validation;

pub use confirm_password_validation::ConfirmPassword;
pub use forgot_password_validation::ForgotPassword;
pub use login_validation::Login;
pub use register_validation::Registration;
pub use update_profile_validation::UpdateProfile;
```

## Resource forms and filters

The `publishing` domain has separate create and update contracts. Any signed-in user can create a blog. The update policy checks the bound blog before the handler runs. The actor supplies the owner in `create_blog`.

```rust
// src/http/validations/publishing/create_blog_validation.rs
#[laravel::input]
#[validate(authenticated)]
pub struct CreateBlog {
    #[validate(required, max_length(255))]
    pub(crate) title: String,
}
```

```rust
// src/http/validations/publishing/update_blog_validation.rs
use crate::models::BlogPolicy;

#[laravel::input]
#[validate(authorize(BlogPolicy::update, route("blog")))]
pub struct UpdateBlog {
    #[validate(required, max_length(255))]
    pub(crate) title: String,
}
```

```rust
// src/http/validations/publishing/list_blogs_validation.rs
use serde::Serialize;

use crate::models::BlogSort;

#[laravel::query]
#[derive(Serialize)]
pub struct ListBlogs {
    #[default]
    pub(crate) sort: BlogSort,
}
```

Re-export these types in `src/http/validations/publishing/mod.rs`. The `BlogSort` enum in `src/models/blog.rs` defaults to `Newest` (see `models`). The handler passes `&filters` to `list_blogs`. Sorting by `?sort=oldest` persists in pagination links, while `?sort=bogus` falls back to the default.

## Verify

Feature tests (`#[laravel::test]`) use the test client's validation assertions to cover:

- guest and signed-in access, including the owner and another user for owned records;
- the declared `anyone`, `authenticated` or policy path;
- each rule's failure, and a missing field versus `null` (`Option` and `Sometimes`);
- each message of a rule that has several;
- `#[transform(..)]` reaching both the `unique` check and the stored value, and trimmed, title-cased or sentence-cased fields stored as the table above says;
- an invalid sort or filter value falling back to its default instead of failing;
- a database rule that doesn't run when `bail` already stopped its field.
