create extension if not exists pg_cron with schema pg_catalog;
create extension if not exists pg_net with schema extensions;

select cron.schedule(
    'rescue-background-jobs',
    '* * * * *',
    $job$
        select net.http_post(
            url := 'https://rescue-api-production.up.railway.app/api/jobs',
            headers := jsonb_build_object(
                'content-type', 'application/json',
                'x-rescue-timestamp', caller.ts,
                'x-rescue-signature', encode(
                    extensions.hmac(
                        convert_to(caller.ts, 'UTF8'),
                        convert_to(secret.decrypted_secret, 'UTF8'),
                        'sha256'
                    ),
                    'hex'
                )
            ),
            body := '{}'::jsonb
        )
        from (
            select extract(epoch from clock_timestamp())::bigint::text as ts
        ) as caller
        cross join (
            select decrypted_secret
            from vault.decrypted_secrets
            where name = 'rescue_cron_secret'
        ) as secret;
    $job$
);
