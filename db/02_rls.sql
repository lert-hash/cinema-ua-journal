-- Row Level Security for schema cinema
do $$ declare t text; begin
  for t in select tablename from pg_tables where schemaname='cinema' loop
    execute format('alter table cinema.%I enable row level security', t);
  end loop;
end $$;

-- public catalogue (read by everyone)
create policy films_read on cinema.films for select using (true);
create policy profiles_read on cinema.profiles for select using (true);
create policy articles_read on cinema.articles for select using (status = 'published' or auth.uid() is not null and exists (select 1 from cinema.profiles p where p.id = auth.uid() and p.is_admin));
create policy reviews_read on cinema.reviews for select using (true);
create policy review_likes_read on cinema.review_likes for select using (true);
create policy votes_read on cinema.votes for select using (true);
create policy follows_read on cinema.follows for select using (true);
create policy celeb_tops_read on cinema.celeb_tops for select using (status = 'published');
create policy celeb_top_items_read on cinema.celeb_top_items for select using (true);
create policy availability_read on cinema.availability for select using (true);
create policy cinemas_read on cinema.cinemas for select using (true);
create policy sessions_read on cinema.sessions for select using (true);
create policy quiz_scores_read on cinema.quiz_scores for select using (true);
create policy playlists_read on cinema.playlists for select using (is_public or owner = auth.uid() or exists (select 1 from cinema.playlist_collaborators c where c.playlist_id = id and c.user_id = auth.uid()));
create policy playlist_items_read on cinema.playlist_items for select using (exists (select 1 from cinema.playlists p where p.id = playlist_id and (p.is_public or p.owner = auth.uid() or exists (select 1 from cinema.playlist_collaborators c where c.playlist_id = p.id and c.user_id = auth.uid()))));
create policy playlist_collab_read on cinema.playlist_collaborators for select using (true);

-- own rows
create policy profiles_update_own on cinema.profiles for update using (id = auth.uid()) with check (id = auth.uid());
create policy reviews_write_own on cinema.reviews for insert with check (user_id = auth.uid());
create policy reviews_update_own on cinema.reviews for update using (user_id = auth.uid()) with check (user_id = auth.uid());
create policy reviews_delete_own on cinema.reviews for delete using (user_id = auth.uid());
create policy review_likes_write_own on cinema.review_likes for insert with check (user_id = auth.uid());
create policy review_likes_delete_own on cinema.review_likes for delete using (user_id = auth.uid());
create policy votes_write_own on cinema.votes for insert with check (user_id = auth.uid());
create policy votes_update_own on cinema.votes for update using (user_id = auth.uid()) with check (user_id = auth.uid());
create policy votes_delete_own on cinema.votes for delete using (user_id = auth.uid());
create policy watchlist_read_own on cinema.watchlist for select using (user_id = auth.uid());
create policy watchlist_write_own on cinema.watchlist for insert with check (user_id = auth.uid());
create policy watchlist_update_own on cinema.watchlist for update using (user_id = auth.uid()) with check (user_id = auth.uid());
create policy watchlist_delete_own on cinema.watchlist for delete using (user_id = auth.uid());
create policy playlists_write_own on cinema.playlists for insert with check (owner = auth.uid());
create policy playlists_update_own on cinema.playlists for update using (owner = auth.uid()) with check (owner = auth.uid());
create policy playlists_delete_own on cinema.playlists for delete using (owner = auth.uid());
create policy playlist_items_write on cinema.playlist_items for insert with check (exists (select 1 from cinema.playlists p where p.id = playlist_id and (p.owner = auth.uid() or exists (select 1 from cinema.playlist_collaborators c where c.playlist_id = p.id and c.user_id = auth.uid()))));
create policy playlist_items_update on cinema.playlist_items for update using (exists (select 1 from cinema.playlists p where p.id = playlist_id and p.owner = auth.uid()));
create policy playlist_items_delete on cinema.playlist_items for delete using (exists (select 1 from cinema.playlists p where p.id = playlist_id and (p.owner = auth.uid() or exists (select 1 from cinema.playlist_collaborators c where c.playlist_id = p.id and c.user_id = auth.uid()))));
create policy follows_write_own on cinema.follows for insert with check (follower_id = auth.uid());
create policy follows_delete_own on cinema.follows for delete using (follower_id = auth.uid());
create policy reports_insert_own on cinema.reports for insert with check (reporter_id = auth.uid());
create policy blocks_insert_own on cinema.blocks for insert with check (blocker_id = auth.uid());
create policy blocks_read_own on cinema.blocks for select using (blocker_id = auth.uid());
create policy blocks_delete_own on cinema.blocks for delete using (blocker_id = auth.uid());
create policy quiz_scores_insert_own on cinema.quiz_scores for insert with check (user_id = auth.uid());
create policy messages_read_own on cinema.messages for select using (sender = auth.uid() or recipient = auth.uid());
create policy companion_interest_read on cinema.companion_interest for select using (user_id = auth.uid() or exists (select 1 from cinema.companion_posts p where p.id = post_id and p.user_id = auth.uid()));
create policy companion_posts_read on cinema.companion_posts for select using (status = 'open' or user_id = auth.uid());
create policy film_states_read_own on cinema.film_states for select using (user_id = auth.uid());
create policy diary_read_own on cinema.diary for select using (user_id = auth.uid());
create policy favorites_read_own on cinema.favorites for select using (user_id = auth.uid());
create policy orders_read_own on cinema.orders for select using (user_id = auth.uid());
create policy order_items_read_own on cinema.order_items for select using (exists (select 1 from cinema.orders o where o.id = order_id and o.user_id = auth.uid()));
create policy order_snacks_read_own on cinema.order_snacks for select using (exists (select 1 from cinema.orders o where o.id = order_id and o.user_id = auth.uid()));
create policy push_subs_read_own on cinema.push_subs for select using (user_id = auth.uid());
create policy contact_hashes_read_own on cinema.contact_hashes for select using (user_id = auth.uid());

-- realtime: allow the client to subscribe to its own message / match changes
alter publication supabase_realtime add table cinema.messages, cinema.companion_interest;
