Optional database CA: put the verified Supabase CA certificate at
`certs/supabase-ca.crt` before building the Lambda image. The build appends it
to the operating system CA bundle; verification remains enabled.
Never place database passwords, private keys, or service account JSON here.
