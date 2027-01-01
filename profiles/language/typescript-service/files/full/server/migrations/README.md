# migrations: the changes to the database, in order.

One file for each change, named so that they sort: `0001_leads.sql`, `0002_lead_notes.sql`.
Never edit a file that has run on the real database: add a new one.

Squawk reads each file before it is merged (SE-2) and stops a change that would lock people out
or lose data. The tests make every change on an empty Postgres (RE-2).

Start a change to a table that exists with these lines. If the database is busy, the change
gives up instead of making everyone wait:

```sql
set local lock_timeout = '2s';
set local statement_timeout = '30s';
```

**Squawk stops something you do want**, such as taking out a column nobody uses any more? Ask
the owner first. Then write `-- squawk-ignore ban-drop-column` on the line above it, with the
reason.
