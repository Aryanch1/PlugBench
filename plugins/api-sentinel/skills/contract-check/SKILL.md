# Contract Check

## When to use this

An endpoint changed and clients may depend on the old shape.

## Steps

1. List every field, type and status code the endpoint returns now.
2. Compare against the previous contract and mark additions, removals and renames.
3. Treat removals and renames as breaking until proven otherwise.
4. Write the migration note a client owner needs, with one example each side.

## Done means

Every breaking change is named with its migration path before release.
