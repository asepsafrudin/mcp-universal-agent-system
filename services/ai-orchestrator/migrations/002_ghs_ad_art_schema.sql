-- Migration: 002_ghs_ad_art_schema.sql
-- Description: Table schema for GHS (Griya Hasanah Sukaasih) AD/ART rules

CREATE TABLE IF NOT EXISTS public.ghs_ad_art (
    id SERIAL PRIMARY KEY,
    category VARCHAR(10) NOT NULL, -- 'AD' or 'ART'
    bab_num VARCHAR(20),
    bab_title VARCHAR(255),
    pasal_num VARCHAR(20) NOT NULL,
    pasal_title VARCHAR(255),
    content TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_ghs_ad_art_category ON public.ghs_ad_art(category);
CREATE INDEX IF NOT EXISTS idx_ghs_ad_art_pasal ON public.ghs_ad_art(pasal_num);
