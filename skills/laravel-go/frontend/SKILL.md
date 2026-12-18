---
name: frontend
description: "Use when building Laravel Go Inertia React pages, typed props, links, forms, flash messages, pagination or shared frontend components."
---

# Laravel Go frontend

Applies to: `resources/js/`, `resources/css/`, `resources/views/` and Inertia responses in the Go app.

Pair with the project's `inertia-frontend` and read the installed `inertia.md`, `pagination.md` and `head.md`. For TypeScript follow `typescript/best-practices` when installed. Check the client versions and the page resolver in the app before deciding how to import or render a page.

## From Go to a page

`inertia.Render("Posts/Show", inertia.Props{"post": actions.GetPost(post)})` resolves to `resources/js/pages/Posts/Show.tsx` in the starter. Match case exactly. Use a PascalCase feature folder with `Index.tsx`, `Show.tsx`, `Create.tsx` and `Edit.tsx` as needed. Keep a page-specific type in the file. Move components, hooks and types used by sibling pages into the feature's `components/`, `hooks/` and `types/`, then into the shared `resources/js/` equivalents when another domain uses them.

For the projected post in `actions` the page only receives an ID and title.

```tsx
interface Props {
    post: { id: number; title: string };
}

export default function Show({ post }: Props) {
    return <h1>{post.title}</h1>;
}
```

- Mirror the action result's `json` tags and the keys in `inertia.Props`. Omit hidden fields. Model optionality accurately. A nullable relationship can be `editor?: User | null` when omission means unloaded. Use strings for UUIDs and for identifiers the server encodes as strings to preserve precision.
- Use `inertia.Middleware.Share` in `bootstrap/app.go` for genuinely global values. Keep resource data and permissions on the page. Check permission flags on the server again when the action is submitted.
- In the starter with `serverHead: true`, check the server head configuration for titles and metadata. Handle deferred props' initial absence. Keep the initial SSR and client renders consistent.

## Forms and navigation

For a create form, supply the URL from a registered Go route or the app's existing route helper. The example receives the store URL in `action`. Its field name matches `CreatePost.Title`'s JSON tag.

```tsx
import { Form } from '@inertiajs/react';

export function PostForm({ action }: { action: string }) {
    return (
        <Form action={action} method="post">
            {({ errors, processing }) => (
                <>
                    <label htmlFor="title">Title</label>
                    <input id="title" name="title" aria-describedby={errors.title ? 'title-error' : undefined} />
                    {errors.title && <p id="title-error">{errors.title}</p>}
                    <button disabled={processing}>Create post</button>
                </>
            )}
        </Form>
    );
}
```

Use Inertia `Link` for internal navigation and `useForm` when the interaction requires programmatic control. Avoid submitting privileged hidden fields. On PATCH omit untouched fields and send null only for intentional clears. Let the server redirect back with field errors. After a successful write redirect to an existing page. For one-time messages call `inertia.Flash(r, "toast", message)` before redirecting, then narrow the value from `usePage().flash`. The starter's shared `status` comes from session flash separately.

Read paginated rows through `posts.data`. Follow the returned URLs with their validated filters, render disabled links when `url` is null and mark the active page. Render safe labels as text. Reset the page when changing filters.

Verify the Inertia props with a feature test, run the app's type, lint and build scripts, and exercise an invalid and a successful submission. With Tailwind v4 use the theme in `resources/css/app.css` and existing components.
