---
name: data
description: "Use when creating or changing Laravel input Data classes, how their fields are normalised (title case for names, a capital first letter for titles and sentences, lowercase emails), output Resources, or the frontend-facing representation of a model, including partial updates."
---

# Data

Applies to: `app/Data/**`. Uses `spatie/laravel-data`; if it's missing, install it with Composer. Publish `data-config` only for custom settings.

## Input Data

- Lives in `app/Data/{Domain}/` as `{Operation}Data`, with readonly properties.
- Built only through an explicit, typed `fromRequest()` that the controller calls after the FormRequest has authorized and validated. Don't use automatic request injection, container resolution, or `from($request)`.
- The factory reads only validated, known fields through typed getters such as `$request->string('name')`, and gives each field its normalisation (see below). Passwords and other opaque values pass through untouched.
- Jobs and commands build the same Data through their own factory.
- An operation that only ever happens as part of a larger create may take that create's Data instead of its own class, such as `CreateProfile::handle(User $user, CreateUserData $data)`.
- Partial-update contracts use [`Optional`](https://spatie.be/docs/laravel-data/v4/as-a-data-transfer-object/optional-properties) properties, so an omitted field differs from an explicit `null`. A table's update grows through one partial-update Data, such as `UpdateUserData` with `string|Optional $email` and later a role, with one factory per form that fills only its fields. The operation writes only the fields that aren't `Optional` (see `repositories`).
- Data is never sent to the frontend or passed wholesale to Eloquent. Actions pass the needed typed input to repositories, which map columns explicitly (see `repositories`).

## Input normalisation

The Data factory trims every string field itself, before any change of letter case, except passwords and other opaque secrets, which pass through untouched. Laravel's global `TrimStrings` and `ConvertEmptyStringsToNull` middleware already trim HTTP input and turn blank strings into `null`, but a job, a command, a test, or an app that removed the middleware calls the same factory, so its normalisation can't depend on the caller. Keep the middleware too; it's the reason a blank optional field arrives as `null` and `filled()` reports it missing.

The Data factory gives each field the letter case its kind needs. Decide the kind from what the field holds, not only from its name: a `name` on a person, pet or city is a name, and a `title` on a todo is sentence text.

| Kind | Examples | Stored as | `NormalizesInput` |
|---|---|---|---|
| Names | People, pets and other animals, countries, cities, companies, places | `Str::title()`: `"jack o'neil"` becomes `"Jack O'neil"` | `self::name()` |
| Each word capitalised, the rest as typed | Job titles, street addresses, book and film titles | `Str::ucwords()`: `"senior DevOps engineer"` becomes `"Senior DevOps Engineer"` | `self::words()` |
| Titles and sentence text | Todo, note and post titles, bodies, descriptions | `Str::ucfirst()`: `"clean the house"` becomes `"Clean the house"` | `self::sentence()` |
| Emails, usernames and codes | | `Str::lower()`, so the `unique` check and the stored value agree | `self::identifier()` |
| Trimmed, otherwise as typed | Slugs, URLs, tokens, phone numbers, and any field the user exempts from letter case | Trimmed only | `->trim()->value()` |
| Never transformed | Passwords and other opaque secrets | Exactly as typed, never trimmed | `->value()` |

- `Str::title()` lowercases the rest of each word and starts a word after a hyphen, so `"mary-jane smith"` becomes `"Mary-Jane Smith"`. Correctly typed names change too: `"McDonald"` becomes `"Mcdonald"`, `"Ludwig van Beethoven"` becomes `"Ludwig Van Beethoven"`, `"da Silva"` becomes `"Da Silva"`, and `"ÉLODIE"` becomes `"Élodie"`. This is the agreed trade-off for names, as in the Laravel Rust skills: names are stored consistently, at the cost of internal capitals and lowercase particles.
- `Str::ucwords()` capitalises each word's first letter and keeps the rest as typed, so it keeps `"DevOps"` where `Str::title()` gives `"Devops"`. It splits only on whitespace (`"mary-jane"` becomes `"Mary-jane"`) and leaves `"ÉLODIE"` as typed, which is why names use `Str::title()`.
- `Str::ucfirst()` changes only the first character: `"clean the HOUSE"` keeps `"HOUSE"`, `"iPhone case"` becomes `"IPhone case"`, and `"3 eggs"` stays as typed. Never use `Str::title()` on sentence text, which would give `"Clean The House"`.

Each transform lives once, in the `NormalizesInput` trait in `app/Data/Concerns/`, one method per kind, and each method trims first; every Data class uses it, so no `fromRequest()` repeats one. laravel-data's casts (`#[WithCast]`) run only through `Data::from()`, which these factories don't use, so they can't hold this.

`app/Data/Concerns/NormalizesInput.php`:

```php
<?php

declare(strict_types=1);

namespace App\Data\Concerns;

use Illuminate\Support\Stringable;

trait NormalizesInput
{
    protected static function name(Stringable $value): string
    {
        return $value->trim()->title()->value();
    }

    protected static function words(Stringable $value): string
    {
        return $value->trim()->ucwords()->value();
    }

    protected static function sentence(Stringable $value): string
    {
        return $value->trim()->ucfirst()->value();
    }

    protected static function identifier(Stringable $value): string
    {
        return $value->trim()->lower()->value();
    }
}
```

## Output Resources

- Also live in `app/Data/{Domain}/`, named `{Noun}Resource`, with camelCase properties matching the frontend type and an explicit, typed `fromModel()`.
- A Resource is the outbound shape for API JSON and Inertia props. Formatting and derived values, such as labels, full names, and money from minor units, are computed in `fromModel()`, so controllers and pages receive them ready.
- Read only selected attributes and already-loaded relations or counts. The action obtains them from a repository before building the Resource (see `actions`, `repositories`); Resources never query or lazy-load.

## Example

`app/Data/Users/CreateUserData.php`:

```php
<?php

declare(strict_types=1);

namespace App\Data\Users;

use App\Data\Concerns\NormalizesInput;
use App\Http\Requests\Users\CreateUserRequest;
use Spatie\LaravelData\Data;

final class CreateUserData extends Data
{
    use NormalizesInput;

    public function __construct(
        public readonly string $name,
        public readonly string $email,
        public readonly ?string $phoneNumber,
        public readonly string $password,
    ) {}

    public static function fromRequest(CreateUserRequest $request): self
    {
        return new self(
            name: self::name($request->string('name')),
            email: self::identifier($request->string('email')),
            phoneNumber: $request->filled('phone_number') ? $request->string('phone_number')->trim()->value() : null,
            password: $request->string('password')->value(),
        );
    }
}
```

`filled()` reports a blank or whitespace-only phone number as missing, so it becomes `null` whether or not the middleware ran. A phone number is trimmed and otherwise kept as typed, and the password isn't trimmed.

`app/Data/Users/UpdateUserData.php` is the one update contract for the `users` table:

```php
<?php

declare(strict_types=1);

namespace App\Data\Users;

use App\Data\Concerns\NormalizesInput;
use App\Http\Requests\Settings\UpdateEmailRequest;
use Spatie\LaravelData\Data;
use Spatie\LaravelData\Optional;

final class UpdateUserData extends Data
{
    use NormalizesInput;

    public function __construct(
        public readonly string|Optional $email = new Optional(),
    ) {}

    public static function fromEmailRequest(UpdateEmailRequest $request): self
    {
        return new self(email: self::identifier($request->string('email')));
    }
}
```

A later field, such as a role, joins as another `Optional` property with its own factory; the email form still leaves it `Optional`, so it isn't written.

`app/Data/Users/UserResource.php`:

```php
<?php

declare(strict_types=1);

namespace App\Data\Users;

use App\Models\User;
use Spatie\LaravelData\Resource;

final class UserResource extends Resource
{
    public function __construct(
        public readonly string $id,
        public readonly string $name,
        public readonly string $email,
        public readonly ?string $phoneNumber,
    ) {}

    public static function fromModel(User $user): self
    {
        return new self(
            id: (string) $user->getKey(),
            name: $user->name,
            email: $user->email,
            phoneNumber: $user->phone_number,
        );
    }
}
```

## Verify

Tests cover:
- each field's normalisation: a name title-cased, a title or sentence with its first letter uppercased, an email lowercased, and a blank optional field as `null`;
- surrounding whitespace stripped from every field except the password, with the request built directly so no middleware runs;
- ignored extra fields;
- passwords passed through untouched, spaces included;
- omitted versus `null` on partial updates;
- building a Resource runs no queries.
