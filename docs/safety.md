# Safety and provenance

## Shadow mode

The default and currently only supported mutation policy is:

```json
{"destructive_forgetting": false}
```

`phantom forget` calculates a proposal. `--apply` is refused unless a memory policy explicitly
allows destructive forgetting; the current implementation allows none. Originals are retained
for every experiment.

## File policy

- Selected image media may receive progressive experimental representations.
- Documents and text may receive semantic metadata but retain exact originals.
- Code, databases, records, keys, configuration, archives, executables, encrypted and unknown
  formats are exact-only by default.

## Reconstruction labels

- `exact`: bit-identical bytes remain available.
- `conventionally_compressed`: a conventional reversible representation is used.
- `lossy`: stored evidence produces an approximate non-generative representation.
- `generated`: missing detail is supplied by a generative process or semantic rendering.

Generated results must carry both `generated: true` and the notice:

> GENERATED RECONSTRUCTION - Not an exact copy of the original.

## Transactional deletion gate

Future destructive execution must construct and verify replacements, fsync blobs, validate the
database transaction, check backup and policy gates, then delete only superseded representations.
The original must never be deleted before conversion succeeds.
