-- Migration 004 UP: Core PostGIS spatial RPCs & least-privilege service_role grants
-- Safe, idempotent, forward-only: preserves all existing rows, buckets, and RLS policies.

-- 1. Core PostGIS spatial RPC functions (referenced by backend GIS engine)
CREATE OR REPLACE FUNCTION public.jaldrishti_find_nearby_assets(
    q_lat DOUBLE PRECISION,
    q_lng DOUBLE PRECISION,
    radius_meters DOUBLE PRECISION DEFAULT 25000.0,
    max_results INTEGER DEFAULT 25
)
RETURNS TABLE (
    id TEXT,
    village TEXT,
    asset_type TEXT,
    asset_id TEXT,
    observation TEXT,
    photo_name TEXT,
    lat DOUBLE PRECISION,
    lng DOUBLE PRECISION,
    status TEXT,
    risk TEXT,
    date_label TEXT,
    quality_score INTEGER,
    cv_confidence DOUBLE PRECISION,
    watershed_code TEXT,
    distance_meters DOUBLE PRECISION
) AS $$
    SELECT
        e.id,
        e.village,
        e.asset_type,
        e.asset_id,
        e.observation,
        e.photo_name,
        e.lat,
        e.lng,
        e.status,
        e.risk,
        e.date_label,
        e.quality_score,
        e.cv_confidence,
        e.watershed_code,
        ST_Distance(
            e.geom::geography,
            ST_SetSRID(ST_MakePoint(q_lng, q_lat), 4326)::geography
        ) AS distance_meters
    FROM public.evidence_points e
    WHERE ST_DWithin(
        e.geom::geography,
        ST_SetSRID(ST_MakePoint(q_lng, q_lat), 4326)::geography,
        radius_meters
    )
    ORDER BY distance_meters ASC
    LIMIT max_results;
$$ LANGUAGE sql STABLE;

CREATE OR REPLACE FUNCTION public.jaldrishti_locate_watershed(
    q_lat DOUBLE PRECISION,
    q_lng DOUBLE PRECISION
)
RETURNS TABLE (
    code TEXT,
    name TEXT,
    region TEXT,
    description TEXT,
    color TEXT,
    area_hectares DOUBLE PRECISION,
    contains_point BOOLEAN,
    distance_meters DOUBLE PRECISION
) AS $$
    SELECT
        w.code,
        w.name,
        w.region,
        w.description,
        w.color,
        w.area_hectares,
        ST_Contains(w.geom, ST_SetSRID(ST_MakePoint(q_lng, q_lat), 4326)) AS contains_point,
        ST_Distance(
            w.geom::geography,
            ST_SetSRID(ST_MakePoint(q_lng, q_lat), 4326)::geography
        ) AS distance_meters
    FROM public.watersheds w
    ORDER BY contains_point DESC, distance_meters ASC
    LIMIT 1;
$$ LANGUAGE sql STABLE;

CREATE OR REPLACE FUNCTION public.jaldrishti_watersheds_geojson()
RETURNS JSONB AS $$
    SELECT jsonb_build_object(
        'type', 'FeatureCollection',
        'features', COALESCE(jsonb_agg(feature), '[]'::jsonb)
    )
    FROM (
        SELECT jsonb_build_object(
            'type', 'Feature',
            'id', w.code,
            'geometry', ST_AsGeoJSON(w.geom)::jsonb,
            'properties', jsonb_build_object(
                'code', w.code,
                'name', w.name,
                'region', w.region,
                'description', w.description,
                'color', w.color,
                'areaHectares', w.area_hectares,
                'assetCount', COUNT(e.id),
                'verifiedCount', COUNT(e.id) FILTER (WHERE e.status = 'Verified'),
                'highRiskCount', COUNT(e.id) FILTER (WHERE e.risk IN ('High', 'Medium'))
            )
        ) AS feature
        FROM public.watersheds w
        LEFT JOIN public.evidence_points e
            ON ST_Contains(w.geom, e.geom)
        GROUP BY w.id
        ORDER BY w.code
    ) sub;
$$ LANGUAGE sql STABLE;

CREATE OR REPLACE FUNCTION public.jaldrishti_evidence_geojson()
RETURNS JSONB AS $$
    SELECT jsonb_build_object(
        'type', 'FeatureCollection',
        'features', COALESCE(jsonb_agg(feature), '[]'::jsonb)
    )
    FROM (
        SELECT jsonb_build_object(
            'type', 'Feature',
            'id', e.id,
            'geometry', ST_AsGeoJSON(e.geom)::jsonb,
            'properties', jsonb_build_object(
                'id', e.id,
                'village', e.village,
                'assetType', e.asset_type,
                'assetId', e.asset_id,
                'observation', e.observation,
                'photoName', e.photo_name,
                'gps', ROUND(e.lat::numeric, 4) || ', ' || ROUND(e.lng::numeric, 4),
                'status', e.status,
                'risk', e.risk,
                'date', e.date_label,
                'qualityScore', e.quality_score,
                'cvConfidence', e.cv_confidence,
                'watershedCode', e.watershed_code
            )
        ) AS feature
        FROM public.evidence_points e
        ORDER BY e.created_at DESC
    ) sub;
$$ LANGUAGE sql STABLE;

-- 2. Least-privilege backend grants ONLY for Supabase service_role (never anon/authenticated)
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'service_role') THEN
        GRANT USAGE ON SCHEMA public TO service_role;

        GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE
            public.schema_migrations,
            public.watersheds,
            public.evidence_points,
            public.ai_detections,
            public.storage_objects,
            public.satellite_scenes,
            public.spectral_index_results,
            public.change_detection_results
        TO service_role;

        GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO service_role;

        GRANT EXECUTE ON FUNCTION
            public.jaldrishti_find_nearby_assets(DOUBLE PRECISION, DOUBLE PRECISION, DOUBLE PRECISION, INTEGER),
            public.jaldrishti_locate_watershed(DOUBLE PRECISION, DOUBLE PRECISION),
            public.jaldrishti_watersheds_geojson(),
            public.jaldrishti_evidence_geojson(),
            public.jaldrishti_bbox_query(DOUBLE PRECISION, DOUBLE PRECISION, DOUBLE PRECISION, DOUBLE PRECISION),
            public.jaldrishti_intersect_polygon(JSONB),
            public.jaldrishti_ai_detections_geojson()
        TO service_role;
    END IF;
END $$;

-- 3. Verify via pg_proc/pg_namespace that all 7 required GIS RPCs exist with expected identity arguments
DO $$
DECLARE
    expected_sigs TEXT[] := ARRAY[
        'jaldrishti_find_nearby_assets(double precision, double precision, double precision, integer)',
        'jaldrishti_locate_watershed(double precision, double precision)',
        'jaldrishti_watersheds_geojson()',
        'jaldrishti_evidence_geojson()',
        'jaldrishti_bbox_query(double precision, double precision, double precision, double precision)',
        'jaldrishti_intersect_polygon(jsonb)',
        'jaldrishti_ai_detections_geojson()'
    ];
    sig TEXT;
BEGIN
    FOREACH sig IN ARRAY expected_sigs LOOP
        IF NOT EXISTS (
            SELECT 1
            FROM pg_proc p
            JOIN pg_namespace n ON n.oid = p.pronamespace
            WHERE n.nspname = 'public'
              AND (p.proname || '(' || pg_get_function_identity_arguments(p.oid) || ')') = sig
        ) THEN
            RAISE EXCEPTION 'Required GIS RPC function missing: public.%', sig;
        END IF;
    END LOOP;
END $$;

INSERT INTO public.schema_migrations (version, description)
VALUES (
    '004_service_role_grants_and_core_rpcs',
    'Create core PostGIS spatial RPCs and grant least-privilege schema/table/sequence/RPC access to service_role'
)
ON CONFLICT (version) DO NOTHING;
