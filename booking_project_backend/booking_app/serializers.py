from django.contrib.auth import get_user_model
from rest_framework import serializers

from booking_app.models import Amenity, Booking, Property

User = get_user_model()

class HostSerializer(serializers.ModelSerializer):
    """Basic host info for property listings."""

    class Meta:
        model = User
        fields = ("id", "username", "email")


class AmenitySerializer(serializers.ModelSerializer):
    """Serializer for property amenities."""

    class Meta:
        model = Amenity
        fields = ("id", "name", "description")


class ReadOnlyPropertySerializer(serializers.ModelSerializer):
    """Read-only serializer for a property and its nested details."""

    host = HostSerializer(read_only=True)
    amenities = AmenitySerializer(many=True, read_only=True)
    photos = serializers.SerializerMethodField()

    class Meta:
        model = Property
        fields = (
            "id",
            "host",
            "title",
            "description",
            "property_type",
            "address",
            "city",
            "state_province",
            "postal_code",
            "country",
            "latitude",
            "longitude",
            "bedrooms",
            "bathrooms",
            "max_guests",
            "price_per_night",
            "status",
            "average_rating",
            "total_reviews",
            "amenities",
            "photos",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields

    def get_photos(self, obj):
        # PropertyPhoto is an optional challenge, so return [] for now so the frontend
        # renders its "No photo available" placeholder. Swap for PropertyPhotoSerializer if added later.
        return []


class CreateUpdatePropertySerializer(serializers.ModelSerializer):
    """Write serializer for hosts creating or updating a property."""

    amenities = serializers.PrimaryKeyRelatedField(
        queryset=Amenity.objects.all(),
        many=True,
        required=False,
    )

    class Meta:
        model = Property
        fields = (
            "id",
            "title",
            "description",
            "property_type",
            "address",
            "city",
            "state_province",
            "postal_code",
            "country",
            "bedrooms",
            "bathrooms",
            "max_guests",
            "price_per_night",
            "status",
            "amenities",
        )
        read_only_fields = ("id",)

    def validate_bedrooms(self, value):
        if value < 0:
            raise serializers.ValidationError("Bedrooms cannot be negative.")
        return value

    def validate_bathrooms(self, value):
        if value <= 0:
            raise serializers.ValidationError("Bathrooms must be greater than 0.")
        return value

    def validate_max_guests(self, value):
        if value < 1:
            raise serializers.ValidationError("Max guests must be at least 1.")
        return value

    def validate_price_per_night(self, value):
        if value <= 0:
            raise serializers.ValidationError("Price per night must be greater than 0.")
        return value

    def create(self, validated_data):
        amenities = validated_data.pop("amenities", None)
        property_obj = super().create(validated_data)
        if amenities is not None:
            property_obj.amenities.set(amenities)
        return property_obj

    def update(self, instance, validated_data):
        amenities = validated_data.pop("amenities", None)
        property_obj = super().update(instance, validated_data)
        if amenities is not None:
            property_obj.amenities.set(amenities)
        return property_obj


class BookingSerializer(serializers.ModelSerializer):
    """Serializer for creating and listing guest bookings with validation."""

    class Meta:
        model = Booking
        fields = (
            "id",
            "property",
            "guest",
            "check_in_date",
            "check_out_date",
            "num_guests",
            "status",
            "nightly_rate",
            "num_nights",
            "subtotal",
            "total_price",
            "created_at",
        )
        read_only_fields = (
            "id",
            "guest",
            "status",
            "nightly_rate",
            "num_nights",
            "subtotal",
            "total_price",
            "created_at",
        )

    def validate_num_guests(self, value):
        if value < 1:
            raise serializers.ValidationError("Number of guests must be at least 1.")
        return value

    def validate(self, attrs):
        property_obj = attrs.get(
            "property", getattr(self.instance, "property", None)
        )
        check_in_date = attrs.get(
            "check_in_date", getattr(self.instance, "check_in_date", None)
        )
        check_out_date = attrs.get(
            "check_out_date", getattr(self.instance, "check_out_date", None)
        )
        num_guests = attrs.get(
            "num_guests", getattr(self.instance, "num_guests", None)
        )

        if check_in_date and check_out_date and check_out_date <= check_in_date:
            raise serializers.ValidationError(
                {"check_out_date": "Check-out date must be after check-in date."}
            )

        if (
            property_obj
            and num_guests is not None
            and num_guests > property_obj.max_guests
        ):
            raise serializers.ValidationError(
                {
                    "num_guests": (
                        "Number of guests cannot exceed the property's "
                        f"maximum of {property_obj.max_guests}."
                    )
                }
            )

        if property_obj and check_in_date and check_out_date:
            overlapping_bookings = Booking.objects.filter(
                property=property_obj,
                status__in=["pending", "confirmed"],
                check_in_date__lte=check_out_date,
                check_out_date__gte=check_in_date,
            )
            if self.instance:
                overlapping_bookings = overlapping_bookings.exclude(
                    pk=self.instance.pk
                )
            if overlapping_bookings.exists():
                raise serializers.ValidationError(
                    "This property is already booked for the selected dates."
                )

        return attrs

