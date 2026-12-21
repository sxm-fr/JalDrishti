-- Migration 004 DOWN: Revoke service_role grants added in 004 and drop core PostGIS RPCs

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'service_role') THEN
        REVOKE EXECUTE ON FUNCTION
            public.jaldrishti_find_nearby_assets(DOUBLE PRECISION, DOUBLE PRECISION, DOUBLE PRECISION, INTEGER),
            public.jaldrishti_locate_watershed(DOUBLE PRECISION, DOUBLE PRECISION),
            public.jaldrishti_watersheds_geojson(),
            public.jaldrishti_evidence_geojson(),
            public.jaldrishti_bbox_query(DOUBLE PRECISION, DOUBLE PRECISION, DOUBLE PRECISION, DOUBLE PRECISION),
            public.jaldrishti_intersect_polygon(JSONB),
            public.jaldrishti_ai_detections_geojson()
        FROM service_role;

        REVOKE SELECT, INSERT, UPDATE, DELETE ON TABLE
            public.schema_migrations,
            public.watersheds,
            public.evidence_points,
            public.ai_detections,
            public.storage_objects,
            public.satellite_scenes,
            public.spectral_index_results,
            public.change_detection_results
        FROM service_role;
    END IF;
END $$;

DROP FUNCTION IF EXISTS public.jaldrishti_evidence_geojson();
DROP FUNCTION IF EXISTS public.jaldrishti_watersheds_geojson();
DROP FUNCTION IF EXISTS public.jaldrishti_locate_watershed(DOUBLE PRECISION, DOUBLE PRECISION);
DROP FUNCTION IF EXISTS public.jaldrishti_find_nearby_assets(DOUBLE PRECISION, DOUBLE PRECISION, DOUBLE PRECISION, INTEGER);

DELETE FROM public.schema_migrations WHERE version = '004_service_role_grants_and_core_rpcs';
