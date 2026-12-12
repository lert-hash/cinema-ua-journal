-- Server functions used by club.html (all called via supabase-js .schema('cinema').rpc(...))
set search_path = cinema, public;

-- helper: make sure the caller has a profile row; returns its id
create or replace function cinema._me() returns uuid
language plpgsql security definer set search_path = cinema, public as $$
declare uid uuid := auth.uid();
begin
  if uid is null then raise exception 'not authenticated'; end if;
  insert into cinema.profiles (id, handle, name)
  values (uid, 'u' || replace(uid::text, '-', ''), null)
  on conflict (id) do nothing;
  return uid;
end $$;

-- helper: find or create a film by imdb / title+year; returns id
create or replace function cinema._film_by(p_imdb text, p_title text, p_year int, p_poster text default null) returns bigint
language plpgsql security definer set search_path = cinema, public as $$
declare fid bigint;
begin
  if p_imdb is not null and p_imdb <> '' then
    select id into fid from cinema.films where imdb = p_imdb order by id limit 1;
    if fid is not null then
      if p_poster is not null then update cinema.films set poster_url = coalesce(poster_url, p_poster) where id = fid; end if;
      return fid;
    end if;
  end if;
  if (p_imdb is null or p_imdb = '') and p_title is not null then
    select id into fid from cinema.films where lower(title) = lower(p_title) and (p_year is null or year is null or year = p_year) order by id limit 1;
    if fid is not null then return fid; end if;
  end if;
  insert into cinema.films (imdb, title, year, poster_url)
  values (nullif(p_imdb, ''), coalesce(nullif(p_title, ''), '—'), p_year, p_poster)
  returning id into fid;
  return fid;
end $$;

-- ensure_profile(p_name, p_handle): create/refresh the caller's profile, return it
create or replace function cinema.ensure_profile(p_name text default null, p_handle text default null)
returns setof cinema.profiles
language plpgsql security definer set search_path = cinema, public as $$
declare uid uuid := auth.uid(); h text; i int := 0;
begin
  if uid is null then raise exception 'not authenticated'; end if;
  if not exists (select 1 from cinema.profiles where id = uid) then
    h := coalesce(nullif(p_handle, ''), 'u' || left(replace(uid::text, '-', ''), 8));
    while exists (select 1 from cinema.profiles where handle = h) loop
      i := i + 1; h := coalesce(nullif(p_handle, ''), 'u' || left(replace(uid::text, '-', ''), 8)) || i::text;
    end loop;
    insert into cinema.profiles (id, handle, name, avatar_col)
    values (uid, h, nullif(p_name, ''), (array['#7f5539','#8e44ad','#2e86ab','#c0392b','#16a085','#d35400','#2c3e50'])[1 + (abs(hashtext(uid::text)) % 7)]);
  elsif p_name is not null and p_name <> '' then
    update cinema.profiles set name = p_name where id = uid and (name is null or name = '');
  end if;
  return query select * from cinema.profiles where id = uid;
end $$;

-- ensure_film(p_id, p_imdb, p_title, p_year, p_poster, p_backdrop): the client keeps its own numeric ids
create or replace function cinema.ensure_film(p_id bigint, p_imdb text default null, p_title text default null, p_year int default null, p_poster text default null, p_backdrop text default null)
returns bigint
language plpgsql security definer set search_path = cinema, public as $$
begin
  insert into cinema.films (id, imdb, title, year, poster_url, backdrop_url)
  values (p_id, nullif(p_imdb, ''), coalesce(nullif(p_title, ''), '—'), p_year, p_poster, p_backdrop)
  on conflict (id) do update set
    imdb = coalesce(cinema.films.imdb, excluded.imdb),
    title = case when cinema.films.title in ('—', '') then excluded.title else cinema.films.title end,
    year = coalesce(cinema.films.year, excluded.year),
    poster_url = coalesce(cinema.films.poster_url, excluded.poster_url),
    backdrop_url = coalesce(cinema.films.backdrop_url, excluded.backdrop_url),
    updated_at = now();
  perform setval(pg_get_serial_sequence('cinema.films', 'id'), greatest((select max(id) from cinema.films), 1));
  return p_id;
end $$;

create or replace function cinema.resolve_film(p_imdb text default null, p_title text default null, p_year int default null)
returns bigint language sql security definer set search_path = cinema, public as $$
  select cinema._film_by(p_imdb, p_title, p_year, null);
$$;

-- my_feed(p_limit): reviews by people I follow
create or replace function cinema.my_feed(p_limit int default 40)
returns table (author_name text, author_col text, author_verified boolean, film_title text, film_imdb text, title text, rating int, verdict int, body text, likes int, created_at timestamptz)
language sql security definer set search_path = cinema, public as $$
  select p.name, p.avatar_col, p.is_verified, f.title, f.imdb, r.title, r.rating, r.verdict, r.body, r.likes, r.created_at
  from cinema.reviews r
  join cinema.profiles p on p.id = r.user_id
  join cinema.films f on f.id = r.film_id
  where r.user_id in (select followee_id from cinema.follows where follower_id = auth.uid())
  order by r.created_at desc
  limit greatest(1, least(coalesce(p_limit, 40), 200));
$$;

-- create_order(...): persist a paid ticket order; returns order id
create or replace function cinema.create_order(p_subtotal numeric, p_service_fee numeric, p_coins int, p_total numeric, p_payment_ref text, p_meta jsonb, p_seats jsonb, p_snacks jsonb)
returns bigint language plpgsql security definer set search_path = cinema, public as $$
declare uid uuid := cinema._me(); oid bigint; s jsonb;
begin
  insert into cinema.orders (user_id, subtotal, service_fee, coins, total, payment_ref, meta)
  values (uid, coalesce(p_subtotal,0), coalesce(p_service_fee,0), coalesce(p_coins,0), coalesce(p_total,0), p_payment_ref, coalesce(p_meta,'{}'::jsonb))
  returning id into oid;
  for s in select * from jsonb_array_elements(coalesce(p_seats,'[]'::jsonb)) loop
    insert into cinema.order_items (order_id, seat, price) values (oid, s->>'seat', (s->>'price')::numeric);
  end loop;
  for s in select * from jsonb_array_elements(coalesce(p_snacks,'[]'::jsonb)) loop
    insert into cinema.order_snacks (order_id, name, qty, price) values (oid, s->>'name', (s->>'qty')::int, (s->>'price')::numeric);
  end loop;
  return oid;
end $$;

-- contacts (hashed e-mails only)
create or replace function cinema.set_my_contact_hash(p_hash text) returns void
language plpgsql security definer set search_path = cinema, public as $$
declare uid uuid := cinema._me();
begin
  if p_hash is null or length(p_hash) < 32 then return; end if;
  insert into cinema.contact_hashes (user_id, email_sha256) values (uid, p_hash)
  on conflict (user_id) do update set email_sha256 = excluded.email_sha256, updated_at = now();
end $$;

create or replace function cinema.friends_by_hashes(p_hashes text[])
returns table (id uuid, name text, handle text, avatar_col text)
language sql security definer set search_path = cinema, public as $$
  select p.id, p.name, p.handle, p.avatar_col
  from cinema.contact_hashes c join cinema.profiles p on p.id = c.user_id
  where c.email_sha256 = any(p_hashes) and p.id <> auth.uid();
$$;

create or replace function cinema.add_collaborator(p_playlist bigint, p_handle text) returns void
language plpgsql security definer set search_path = cinema, public as $$
declare uid uuid := cinema._me(); other uuid;
begin
  if not exists (select 1 from cinema.playlists where id = p_playlist and owner = uid) then raise exception 'not owner'; end if;
  select id into other from cinema.profiles where handle = p_handle;
  if other is null then raise exception 'no such user'; end if;
  insert into cinema.playlist_collaborators (playlist_id, user_id) values (p_playlist, other) on conflict do nothing;
  update cinema.playlists set is_collaborative = true where id = p_playlist;
end $$;

-- ---------- direct messages (only after a companion match, and never when blocked) ----------
create or replace function cinema._matched(a uuid, b uuid) returns boolean
language sql security definer set search_path = cinema, public as $$
  select exists (
    select 1 from cinema.companion_interest i join cinema.companion_posts p on p.id = i.post_id
    where i.status = 'accepted' and ((p.user_id = a and i.user_id = b) or (p.user_id = b and i.user_id = a))
  ) or exists (select 1 from cinema.profiles where id = a and is_admin) or exists (select 1 from cinema.profiles where id = b and is_admin);
$$;

create or replace function cinema.dm_send(p_to uuid, p_body text) returns bigint
language plpgsql security definer set search_path = cinema, public as $$
declare uid uuid := cinema._me(); mid bigint;
begin
  if p_to is null or p_to = uid then raise exception 'bad recipient'; end if;
  if exists (select 1 from cinema.blocks where (blocker_id = p_to and blocked_id = uid) or (blocker_id = uid and blocked_id = p_to)) then raise exception 'blocked'; end if;
  if not cinema._matched(uid, p_to) then raise exception 'not matched'; end if;
  if p_body is null or length(trim(p_body)) = 0 then raise exception 'empty'; end if;
  insert into cinema.messages (sender, recipient, body) values (uid, p_to, left(p_body, 2000)) returning id into mid;
  return mid;
end $$;

create or replace function cinema.dm_thread(p_other uuid, p_limit int default 100)
returns table (id bigint, body text, mine boolean, created_at timestamptz)
language sql security definer set search_path = cinema, public as $$
  select * from (
    select m.id, m.body, (m.sender = auth.uid()) as mine, m.created_at
    from cinema.messages m
    where (m.sender = auth.uid() and m.recipient = p_other) or (m.sender = p_other and m.recipient = auth.uid())
    order by m.created_at desc limit greatest(1, least(coalesce(p_limit,100), 500))
  ) t order by created_at asc;
$$;

create or replace function cinema.dm_read(p_other uuid) returns void
language sql security definer set search_path = cinema, public as $$
  update cinema.messages set read_at = now() where recipient = auth.uid() and sender = p_other and read_at is null;
$$;

create or replace function cinema.dm_conversations()
returns table (other uuid, name text, handle text, last_body text, last_at timestamptz, unread int)
language sql security definer set search_path = cinema, public as $$
  with mine as (
    select case when sender = auth.uid() then recipient else sender end as other, body, created_at,
           (recipient = auth.uid() and read_at is null) as is_unread
    from cinema.messages where sender = auth.uid() or recipient = auth.uid()
  ), agg as (
    select other, max(created_at) as last_at, sum(case when is_unread then 1 else 0 end)::int as unread from mine group by other
  )
  select a.other, p.name, p.handle, (select body from mine m where m.other = a.other order by created_at desc limit 1), a.last_at, a.unread
  from agg a join cinema.profiles p on p.id = a.other
  order by a.last_at desc;
$$;

create or replace function cinema.set_my_photo(p_url text) returns void
language sql security definer set search_path = cinema, public as $$
  update cinema.profiles set photo_url = p_url where id = cinema._me();
$$;

create or replace function cinema.save_push_sub(p_endpoint text, p_p256dh text, p_auth text, p_ua text default null) returns void
language plpgsql security definer set search_path = cinema, public as $$
declare uid uuid := cinema._me();
begin
  insert into cinema.push_subs (user_id, endpoint, p256dh, auth, ua) values (uid, p_endpoint, p_p256dh, p_auth, p_ua)
  on conflict (endpoint) do update set user_id = excluded.user_id, p256dh = excluded.p256dh, auth = excluded.auth, ua = excluded.ua;
end $$;

-- ---------- ratings / diary / favorites ----------
create or replace function cinema.my_states()
returns table (imdb text, rating numeric, liked boolean, watched boolean)
language sql security definer set search_path = cinema, public as $$
  select f.imdb, s.rating, s.liked, s.watched from cinema.film_states s join cinema.films f on f.id = s.film_id
  where s.user_id = auth.uid() and f.imdb is not null;
$$;

create or replace function cinema.rate_film(p_imdb text, p_title text, p_year int, p_poster text, p_rating numeric, p_liked boolean default false, p_watched boolean default false) returns void
language plpgsql security definer set search_path = cinema, public as $$
declare uid uuid := cinema._me(); fid bigint := cinema._film_by(p_imdb, p_title, p_year, p_poster);
begin
  insert into cinema.film_states (user_id, film_id, rating, liked, watched) values (uid, fid, p_rating, coalesce(p_liked,false), coalesce(p_watched,false) or p_rating is not null)
  on conflict (user_id, film_id) do update set rating = excluded.rating, liked = excluded.liked, watched = excluded.watched or cinema.film_states.watched, updated_at = now();
end $$;

create or replace function cinema.diary_log(p_imdb text, p_title text, p_year int, p_poster text, p_rating numeric default null, p_liked boolean default false, p_note text default null, p_watched_on date default null, p_rewatch boolean default false) returns bigint
language plpgsql security definer set search_path = cinema, public as $$
declare uid uuid := cinema._me(); fid bigint := cinema._film_by(p_imdb, p_title, p_year, p_poster); did bigint;
begin
  insert into cinema.diary (user_id, film_id, rating, liked, note, watched_on, rewatch)
  values (uid, fid, p_rating, coalesce(p_liked,false), p_note, coalesce(p_watched_on, current_date), coalesce(p_rewatch,false)) returning id into did;
  insert into cinema.film_states (user_id, film_id, rating, liked, watched) values (uid, fid, p_rating, coalesce(p_liked,false), true)
  on conflict (user_id, film_id) do update set rating = coalesce(excluded.rating, cinema.film_states.rating), liked = excluded.liked or cinema.film_states.liked, watched = true, updated_at = now();
  return did;
end $$;

create or replace function cinema.my_diary(p_limit int default 30)
returns table (id bigint, imdb text, title text, yr int, rating numeric, liked boolean, note text, watched_on date, rewatch boolean, created_at timestamptz)
language sql security definer set search_path = cinema, public as $$
  select d.id, f.imdb, f.title, f.year, d.rating, d.liked, d.note, d.watched_on, d.rewatch, d.created_at
  from cinema.diary d join cinema.films f on f.id = d.film_id
  where d.user_id = auth.uid() order by d.watched_on desc nulls last, d.created_at desc
  limit greatest(1, least(coalesce(p_limit,30), 1000));
$$;

create or replace function cinema.set_favorite(p_slot int, p_imdb text, p_title text, p_year int, p_poster text) returns void
language plpgsql security definer set search_path = cinema, public as $$
declare uid uuid := cinema._me(); fid bigint := cinema._film_by(p_imdb, p_title, p_year, p_poster);
begin
  if p_slot < 1 or p_slot > 4 then raise exception 'bad slot'; end if;
  insert into cinema.favorites (user_id, slot, film_id) values (uid, p_slot, fid)
  on conflict (user_id, slot) do update set film_id = excluded.film_id;
end $$;

create or replace function cinema.clear_favorite(p_slot int) returns void
language sql security definer set search_path = cinema, public as $$
  delete from cinema.favorites where user_id = auth.uid() and slot = p_slot;
$$;

create or replace function cinema.my_favorites()
returns table (slot int, imdb text, title text)
language sql security definer set search_path = cinema, public as $$
  select v.slot, f.imdb, f.title from cinema.favorites v join cinema.films f on f.id = v.film_id where v.user_id = auth.uid() order by v.slot;
$$;

create or replace function cinema.top_reviews(p_limit int default 12)
returns table (imdb text, rating int, title text, body text, likes int, verified boolean, author text, film_title text, yr int)
language sql security definer set search_path = cinema, public as $$
  select f.imdb, r.rating, r.title, r.body, r.likes, r.verified_purchase, p.name, f.title, f.year
  from cinema.reviews r join cinema.profiles p on p.id = r.user_id join cinema.films f on f.id = r.film_id
  where r.body is not null and length(r.body) > 60
  order by r.likes desc, r.created_at desc
  limit greatest(1, least(coalesce(p_limit,12), 100));
$$;

create or replace function cinema.user_top(p_handle text, p_limit int default 40)
returns table (imdb text, rating numeric, title text)
language sql security definer set search_path = cinema, public as $$
  select f.imdb, s.rating, f.title
  from cinema.film_states s join cinema.profiles p on p.id = s.user_id join cinema.films f on f.id = s.film_id
  where p.handle = p_handle and f.imdb is not null and s.rating is not null
  order by s.rating desc, s.updated_at desc
  limit greatest(1, least(coalesce(p_limit,40), 200));
$$;

-- taste_twin(): the member whose ratings overlap mine the most (cosine-like similarity on shared films)
create or replace function cinema.taste_twin() returns jsonb
language plpgsql security definer set search_path = cinema, public as $$
declare uid uuid := auth.uid(); tw record; recs jsonb;
begin
  if uid is null then return jsonb_build_object('ok', false); end if;
  select o.user_id, p.name, p.handle, count(*) as overlap,
         round(100 * (1 - avg(abs(coalesce(m.rating,0) - coalesce(o.rating,0))) / 5))::int as sim
  into tw
  from cinema.film_states m join cinema.film_states o on o.film_id = m.film_id and o.user_id <> m.user_id
  join cinema.profiles p on p.id = o.user_id
  where m.user_id = uid and m.rating is not null and o.rating is not null
  group by o.user_id, p.name, p.handle having count(*) >= 3
  order by sim desc, overlap desc limit 1;
  if tw.user_id is null then return jsonb_build_object('ok', false); end if;
  select coalesce(jsonb_agg(jsonb_build_object('imdb', f.imdb, 'title', f.title)), '[]'::jsonb) into recs
  from (
    select o.film_id from cinema.film_states o
    where o.user_id = tw.user_id and o.rating >= 4
      and not exists (select 1 from cinema.film_states m where m.user_id = uid and m.film_id = o.film_id)
    order by o.rating desc limit 8
  ) x join cinema.films f on f.id = x.film_id where f.imdb is not null;
  return jsonb_build_object('ok', true, 'twin', jsonb_build_object('name', tw.name, 'handle', tw.handle, 'overlap', tw.overlap, 'sim', tw.sim), 'recs', recs);
end $$;

-- ---------- companions ----------
create or replace function cinema.companions_for(p_imdb text)
returns table (id bigint, name text, handle text, mode text, city text, when_text text, note text, is_mine boolean, reacted boolean)
language sql security definer set search_path = cinema, public as $$
  select c.id, p.name, p.handle, c.mode, c.city, c.when_text, c.note, (c.user_id = auth.uid()) as is_mine,
         exists (select 1 from cinema.companion_interest i where i.post_id = c.id and i.user_id = auth.uid()) as reacted
  from cinema.companion_posts c join cinema.profiles p on p.id = c.user_id
  where c.imdb = p_imdb and c.status = 'open' and c.created_at > now() - interval '30 days'
    and not exists (select 1 from cinema.blocks b where (b.blocker_id = c.user_id and b.blocked_id = auth.uid()) or (b.blocker_id = auth.uid() and b.blocked_id = c.user_id))
  order by c.created_at desc limit 40;
$$;

create or replace function cinema.companion_post(p_imdb text, p_title text, p_city text, p_when text, p_mode text, p_note text, p_seeking text default 'any', p_gender text default null) returns bigint
language plpgsql security definer set search_path = cinema, public as $$
declare uid uuid := cinema._me(); fid bigint := cinema._film_by(p_imdb, p_title, null, null); pid bigint;
begin
  insert into cinema.companion_posts (user_id, film_id, imdb, film_title, city, when_text, mode, note, seeking, gender)
  values (uid, fid, p_imdb, p_title, left(p_city,60), left(p_when,80), case when p_mode = 'date' then 'date' else 'company' end, left(p_note,300), coalesce(p_seeking,'any'), p_gender)
  returning id into pid;
  return pid;
end $$;

create or replace function cinema.companion_react(p_post bigint) returns void
language plpgsql security definer set search_path = cinema, public as $$
declare uid uuid := cinema._me();
begin
  if exists (select 1 from cinema.companion_posts where id = p_post and user_id = uid) then raise exception 'own post'; end if;
  insert into cinema.companion_interest (post_id, user_id) values (p_post, uid) on conflict do nothing;
end $$;

create or replace function cinema.companion_accept(p_interest bigint) returns void
language plpgsql security definer set search_path = cinema, public as $$
declare uid uuid := cinema._me();
begin
  update cinema.companion_interest i set status = 'accepted'
  from cinema.companion_posts p where p.id = i.post_id and i.id = p_interest and p.user_id = uid;
end $$;

create or replace function cinema.companion_me() returns jsonb
language sql security definer set search_path = cinema, public as $$
  select jsonb_build_object(
    'posts', coalesce((select jsonb_agg(jsonb_build_object('id', c.id, 'film', c.film_title, 'mode', c.mode, 'city', c.city, 'when', c.when_text,
                'interests', coalesce((select jsonb_agg(jsonb_build_object('interest_id', i.id, 'name', p.name, 'handle', p.handle, 'status', i.status) order by i.created_at)
                                        from cinema.companion_interest i join cinema.profiles p on p.id = i.user_id where i.post_id = c.id), '[]'::jsonb)) order by c.created_at desc)
              from cinema.companion_posts c where c.user_id = auth.uid()), '[]'::jsonb),
    'matches', coalesce((select jsonb_agg(x) from (
        select jsonb_build_object('name', p.name, 'handle', p.handle, 'film', c.film_title) as x
        from cinema.companion_interest i join cinema.companion_posts c on c.id = i.post_id join cinema.profiles p on p.id = i.user_id
        where i.status = 'accepted' and c.user_id = auth.uid()
        union all
        select jsonb_build_object('name', p.name, 'handle', p.handle, 'film', c.film_title)
        from cinema.companion_interest i join cinema.companion_posts c on c.id = i.post_id join cinema.profiles p on p.id = c.user_id
        where i.status = 'accepted' and i.user_id = auth.uid()
      ) m), '[]'::jsonb)
  );
$$;

create or replace function cinema.quiz_top(p_mode text default 'all', p_limit int default 10)
returns table (name text, score int)
language sql security definer set search_path = cinema, public as $$
  select coalesce(p.name, 'Гравець'), max(q.score)::int as score
  from cinema.quiz_scores q join cinema.profiles p on p.id = q.user_id
  where q.mode = coalesce(p_mode,'all')
  group by p.id, p.name order by score desc, min(q.created_at) asc
  limit greatest(1, least(coalesce(p_limit,10), 50));
$$;

-- ---------- execute grants ----------
revoke all on function cinema._me() from public;
revoke all on function cinema._film_by(text, text, int, text) from public;
revoke all on function cinema._matched(uuid, uuid) from public;
grant execute on all functions in schema cinema to authenticated, service_role;
grant execute on function cinema.top_reviews(int), cinema.quiz_top(text, int), cinema.user_top(text, int), cinema.companions_for(text) to anon;
