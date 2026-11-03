from rest_framework import serializers
from django.conf import settings
from django.utils import timezone

from availability.services.ai_provider import validate_ai_provider_endpoint, AIProviderConfigurationError
from .models import Event, CustomHoliday, AvailabilityOverride, AvailabilitySetting, EventCategory, UserSettings, ConflictAlert, ShareLink, PublicBooking
from availability.services.timezones import normalize_timezone
from career.models import Application

class EventCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = EventCategory
        fields = ['id', 'name', 'color', 'icon', 'is_locked']

class EventSerializer(serializers.ModelSerializer):
    category_details = EventCategorySerializer(source='category', read_only=True)
    application_details = serializers.SerializerMethodField()
    
    class Meta:
        model = Event
        fields = [
            'id', 'name', 'date', 'end_date', 'start_time', 'end_time', 'timezone',
            'category', 'category_details', 'color',
            'location_type', 'location', 'meeting_link',
            'is_recurring', 'recurrence_rule', 'parent_event',
            'span_parent', 'override_date',
            'application', 'application_details',
            'notes', 'reminder_minutes', 'is_all_day', 'is_locked',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['created_at', 'updated_at']

    def get_fields(self):
        fields = super().get_fields()
        request = self.context.get('request')
        if request and getattr(request, 'user', None) and request.user.is_authenticated:
            fields['application'].queryset = Application.objects.filter(user=request.user)
            fields['category'].queryset = EventCategory.objects.filter(user=request.user)
            fields['parent_event'].queryset = Event.objects.filter(user=request.user)
        else:
            fields['application'].queryset = Application.objects.none()
            fields['category'].queryset = EventCategory.objects.none()
            fields['parent_event'].queryset = Event.objects.none()
        return fields

    def get_application_details(self, obj):
        if not obj.application:
            return None
        return {
            'id': obj.application.id,
            'company': obj.application.company.name if obj.application.company else 'Unknown',
            'role': obj.application.role_title,
            'status': obj.application.status
        }

    def validate_timezone(self, value):
        return normalize_timezone(value, raise_exception=True)

    def validate(self, attrs):
        # PATCH may send only one of the two, so fall back to what is already stored.
        start = attrs.get('date', getattr(self.instance, 'date', None))
        end = attrs.get('end_date', getattr(self.instance, 'end_date', None))
        if start and end and end < start:
            raise serializers.ValidationError(
                {'end_date': 'The end date cannot be before the start date.'}
            )
        return attrs

class CustomHolidaySerializer(serializers.ModelSerializer):
    class Meta:
        model = CustomHoliday
        fields = ['id', 'date', 'group_id', 'description', 'holiday_type', 'is_recurring', 'is_locked', 'tab', 'pto_experience_ids', 'counts_as_pto']

class AvailabilityOverrideSerializer(serializers.ModelSerializer):
    class Meta:
        model = AvailabilityOverride
        fields = ['id', 'date', 'availability_text', 'updated_at']
        read_only_fields = ['updated_at']

class AvailabilitySettingSerializer(serializers.ModelSerializer):
    class Meta:
        model = AvailabilitySetting
        fields = ['id', 'key', 'value']

class UserSettingsSerializer(serializers.ModelSerializer):
    MOBILE_TOOLBAR_ROUTE_KEYS = {
        '__smart__',
        # Retired routes: old saved toolbars still carry them and must keep validating.
        '/',
        '/command-center',
        '/overview',
        '/availability',
        '/events',
        '/holidays',
        '/applications',
        '/offers',
        '/income',
        '/documents',
        '/tasks',
        '/experience',
        '/contacts',
        '/jd-reports',
        '/ai-tools?tab=cover-letters',
        '/ai-tools?tab=negotiation-results',
        '/ai-tools?tab=promotion-reviews',
        '/analytics',
    }

    ai_provider_api_key = serializers.CharField(
        write_only=True,
        required=False,
        allow_blank=True,
        trim_whitespace=False,
    )
    ai_provider_api_key_configured = serializers.SerializerMethodField()
    ai_provider_api_key_masked = serializers.SerializerMethodField()
    email = serializers.EmailField(source='user.email', read_only=True)

    class Meta:
        model = UserSettings
        fields = [
            'id', 'work_start_time', 'work_end_time', 'work_time_ranges', 'work_days',
            'default_event_duration', 'buffer_time', 'availability_weeks', 'primary_timezone',
            'theme', 'notification_preferences', 'global_availability',
            'ghosting_threshold_days', 'default_event_category',
            'default_mpg', 'default_gas_price_per_gallon',
            'ignored_observed_holidays', 'employment_types', 'holiday_tabs', 'default_holiday_color', 'default_holiday_counts_as_pto', 'observed_holiday_color', 'application_stages', 'hidden_nav_items', 'hidden_income_roles', 'hidden_income_years',
            'offer_adjustment_settings',
            'mobile_toolbar_items',
            'nav_item_order',
            'nav_item_labels',
            'custom_analytics_widgets',
            'analytics_widget_order',
            'analytics_widgets_enabled',
            'contact_network_positions',
            'is_locked',
            'ai_provider_adapter', 'ai_provider_endpoint', 'ai_provider_model', 'ai_provider_api_key',
            'ai_provider_api_key_configured', 'ai_provider_api_key_masked',
            'account_deletion_requested_at', 'account_deletion_scheduled_for',
            'display_name', 'profile_picture', 'email',
            'created_at', 'updated_at'
        ]
        read_only_fields = [
            'account_deletion_requested_at',
            'account_deletion_scheduled_for',
            'created_at',
            'updated_at',
        ]

    def get_fields(self):
        fields = super().get_fields()
        request = self.context.get('request')
        if request and getattr(request, 'user', None) and request.user.is_authenticated:
            fields['default_event_category'].queryset = EventCategory.objects.filter(user=request.user)
        else:
            fields['default_event_category'].queryset = EventCategory.objects.none()
        return fields

    NAV_LABEL_MAX_LENGTH = 40
    NAV_LABEL_ROUTE_KEYS = (MOBILE_TOOLBAR_ROUTE_KEYS - {'__smart__'}) | {
        '/settings',
        'intelligence',
        'grp-1',
        'grp-2',
        'grp-3',
    }

    def validate_mobile_toolbar_items(self, value):
        if not isinstance(value, list):
            raise serializers.ValidationError('Mobile toolbar items must be a list.')
        if len(value) > 4:
            raise serializers.ValidationError('Choose no more than 4 mobile toolbar items.')
        if any(not isinstance(key, str) or key not in self.MOBILE_TOOLBAR_ROUTE_KEYS for key in value):
            raise serializers.ValidationError('One or more mobile toolbar items are invalid.')
        if len(value) != len(set(value)):
            raise serializers.ValidationError('Mobile toolbar items cannot contain duplicates.')
        return value

    def validate_nav_item_labels(self, value):
        if not isinstance(value, dict):
            raise serializers.ValidationError('Navigation names must be an object.')

        cleaned = {}
        for key, label in value.items():
            if not isinstance(key, str) or key not in self.NAV_LABEL_ROUTE_KEYS:
                raise serializers.ValidationError('One or more navigation keys are invalid.')
            if not isinstance(label, str):
                raise serializers.ValidationError('Navigation names must be text.')
            trimmed = label.strip()
            if len(trimmed) > self.NAV_LABEL_MAX_LENGTH:
                raise serializers.ValidationError(
                    f'Keep navigation names to {self.NAV_LABEL_MAX_LENGTH} characters or fewer.'
                )
            # An empty name means "use the built-in one", so it is dropped rather than stored.
            if trimmed:
                cleaned[key] = trimmed
        return cleaned

    def get_ai_provider_api_key_configured(self, obj):
        return obj.has_ai_provider_api_key()

    def get_ai_provider_api_key_masked(self, obj):
        return obj.get_ai_provider_api_key_masked()

    def validate_ai_provider_endpoint(self, value):
        try:
            return validate_ai_provider_endpoint(value)
        except AIProviderConfigurationError as exc:
            raise serializers.ValidationError(str(exc))

    def validate_availability_weeks(self, value):
        if value < 1:
            raise serializers.ValidationError('Availability range must be at least 1 week.')
        return value

    def validate_primary_timezone(self, value):
        return normalize_timezone(value, raise_exception=True)

    def create(self, validated_data):
        api_key = validated_data.pop('ai_provider_api_key', None)
        instance = super().create(validated_data)
        if api_key is not None:
            if api_key.strip():
                instance.set_ai_provider_api_key(api_key)
            else:
                instance.clear_ai_provider_api_key()
            instance.save(update_fields=['ai_provider_api_key_encrypted', 'updated_at'])
        return instance

    def update(self, instance, validated_data):
        api_key = validated_data.pop('ai_provider_api_key', None)
        instance = super().update(instance, validated_data)
        if api_key is not None:
            if api_key.strip():
                instance.set_ai_provider_api_key(api_key)
            else:
                instance.clear_ai_provider_api_key()
            instance.save(update_fields=['ai_provider_api_key_encrypted', 'updated_at'])
        return instance


class AIProviderChatMessageSerializer(serializers.Serializer):
    role = serializers.ChoiceField(choices=['system', 'user', 'assistant'])
    content = serializers.CharField(trim_whitespace=False)


class AIProviderChatCompletionRequestSerializer(serializers.Serializer):
    messages = AIProviderChatMessageSerializer(many=True, allow_empty=False)
    temperature = serializers.FloatField(required=False, min_value=0, max_value=2)

class ConflictAlertSerializer(serializers.ModelSerializer):
    event1_details = EventSerializer(source='event1', read_only=True)
    event2_details = EventSerializer(source='event2', read_only=True)
    
    class Meta:
        model = ConflictAlert
        fields = ['id', 'event1', 'event2', 'event1_details', 'event2_details', 'detected_at', 'resolved']
        read_only_fields = ['detected_at']

class ShareLinkSerializer(serializers.ModelSerializer):
    is_expired = serializers.BooleanField(read_only=True)
    booking_analytics = serializers.SerializerMethodField()

    class Meta:
        model = ShareLink
        fields = [
            'id',
            'uuid',
            'title',
            'host_display_name',
            'host_email',
            'public_note',
            'duration_days',
            'booking_block_minutes',
            'buffer_minutes',
            'max_bookings_per_day',
            'allow_reschedule_cancel',
            'reschedule_cancel_deadline_hours',
            'intake_questions',
            'created_at',
            'expires_at',
            'is_active',
            'is_expired',
            'is_locked',
            'booking_analytics',
        ]
        read_only_fields = ['created_at', 'is_expired', 'booking_analytics']

    def get_booking_analytics(self, obj):
        bookings = obj.bookings.all()
        today = timezone.now().date()
        active = 0
        canceled = 0
        upcoming = 0
        for booking in bookings:
            if booking.status == PublicBooking.STATUS_CANCELED:
                canceled += 1
                continue
            active += 1
            if booking.date >= today:
                upcoming += 1
        return {
            'total': active + canceled,
            'active': active,
            'canceled': canceled,
            'upcoming': upcoming,
        }


class PublicBookingSerializer(serializers.ModelSerializer):
    reschedule_url = serializers.SerializerMethodField()
    cancel_url = serializers.SerializerMethodField()
    ics_url = serializers.SerializerMethodField()

    class Meta:
        model = PublicBooking
        fields = [
            'id',
            'uuid',
            'share_link',
            'share_link_title',
            'name',
            'email',
            'date',
            'start_time',
            'end_time',
            'timezone',
            'notes',
            'intake_answers',
            'cancel_reason',
            'status',
            'is_locked',
            'reschedule_url',
            'cancel_url',
            'ics_url',
            'created_at',
        ]
        read_only_fields = ['uuid', 'created_at', 'reschedule_url', 'cancel_url', 'ics_url']

    share_link_title = serializers.CharField(source='share_link.title', read_only=True)

    def _absolute_booking_url(self, obj, suffix):
        request = self.context.get('request')
        path = f'/book/{obj.share_link.uuid}/{obj.uuid}/{suffix}'
        frontend_base_url = getattr(settings, 'PUBLIC_FRONTEND_BASE_URL', '')
        if frontend_base_url:
            return f'{frontend_base_url}{path}'
        return request.build_absolute_uri(path) if request else path

    def get_reschedule_url(self, obj):
        if not obj.share_link.allow_reschedule_cancel:
            return ''
        return self._absolute_booking_url(obj, 'reschedule')

    def get_cancel_url(self, obj):
        if not obj.share_link.allow_reschedule_cancel:
            return ''
        return self._absolute_booking_url(obj, 'cancel')

    def get_ics_url(self, obj):
        request = self.context.get('request')
        path = f'/api/booking/{obj.share_link.uuid}/manage/{obj.uuid}/ics/'
        return request.build_absolute_uri(path) if request else path

    def validate_timezone(self, value):
        return normalize_timezone(value, raise_exception=True)
