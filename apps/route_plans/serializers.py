from rest_framework import serializers


class LocationInputSerializer(serializers.Serializer):
    address = serializers.CharField(required=False, allow_blank=False)
    latitude = serializers.FloatField(required=False)
    longitude = serializers.FloatField(required=False)

    def validate(self, attrs):
        has_address = bool(attrs.get("address"))
        has_lat = "latitude" in attrs
        has_lon = "longitude" in attrs
        has_coordinates = has_lat and has_lon

        if has_lat != has_lon:
            raise serializers.ValidationError("Provide both latitude and longitude.")
        if has_address == has_coordinates:
            raise serializers.ValidationError(
                "Provide either address or the latitude/longitude pair."
            )
        if has_coordinates:
            lat = attrs["latitude"]
            lon = attrs["longitude"]
            if not -90 <= lat <= 90 or not -180 <= lon <= 180:
                raise serializers.ValidationError("Invalid coordinates.")
        return attrs


class RoutePlanRequestSerializer(serializers.Serializer):
    origin = LocationInputSerializer()
    destination = LocationInputSerializer()
    corridor_miles = serializers.FloatField(default=5.0, min_value=0.5, max_value=25.0)
