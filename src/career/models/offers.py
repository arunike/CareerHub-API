import re
from datetime import time

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models


class Offer(models.Model):
    EQUITY_LIQUIDITY_CHOICES = [
        ('LIQUID', 'Public or Freely Tradable'),
        ('BUYBACK', 'Private with Company Buyback'),
        ('ILLIQUID', 'Private and Not Sellable'),
    ]

    application = models.OneToOneField('career.Application', on_delete=models.CASCADE, related_name='offer')
    
    base_salary = models.DecimalField(max_digits=12, decimal_places=2, help_text="Annual Base Salary")
    bonus = models.DecimalField(max_digits=12, decimal_places=2, default=0, help_text="Annual Target Bonus")
    equity = models.DecimalField(max_digits=12, decimal_places=2, default=0, help_text="Annualized Equity Value")
    equity_total_grant = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True, help_text="Total equity grant value")
    equity_vesting_percent = models.DecimalField(max_digits=5, decimal_places=2, default=25, help_text="Annual vesting percent used for annualized equity")
    equity_vesting_schedule = models.JSONField(default=list, blank=True, help_text="Four-year equity vesting percentages, e.g. [20, 20, 30, 30]")
    equity_liquidity = models.CharField(max_length=20, choices=EQUITY_LIQUIDITY_CHOICES, default='LIQUID')
    equity_cliff_months = models.PositiveSmallIntegerField(default=12, db_default=12, help_text="Months before the first equity vests")
    equity_vests_per_year = models.PositiveSmallIntegerField(default=4, db_default=4, help_text="Vest occasions per year, e.g. 2 for twice a year")
    equity_vesting_years = models.PositiveSmallIntegerField(default=4, db_default=4, help_text="Years over which the initial grant vests")
    equity_vest_overrides = models.JSONField(
        default=list, blank=True,
        help_text='Vest dates that differ from the generated cadence, [{"months": 12, "date": "2026-07-01"}]',
    )
    annual_refresh_value = models.DecimalField(
        max_digits=12, decimal_places=2, default=0,
        help_text="Optional annual equity refresh grant value. 0 disables refresh modelling.",
    )
    refresh_starts_year = models.SmallIntegerField(
        default=2,
        help_text="First year a refresh grant is issued. Refreshes vest evenly over four years.",
    )
    equity_buyback_value = models.DecimalField(max_digits=12, decimal_places=2, default=0, help_text="Annual equity value realizable through a company buyback")
    equity_ticker = models.CharField(max_length=12, blank=True, help_text="Ticker whose latest price reprices this grant, e.g. GOOG")
    equity_shares = models.DecimalField(max_digits=14, decimal_places=4, null=True, blank=True, help_text="Total shares in the grant, if known")
    equity_grant_price = models.DecimalField(max_digits=12, decimal_places=4, null=True, blank=True, help_text="Price per share when the grant was made")
    equity_current_price = models.DecimalField(max_digits=12, decimal_places=4, null=True, blank=True, help_text="Latest price per share for a company with no ticker, e.g. a private buyback")
    equity_price_points = models.JSONField(
        default=list, blank=True,
        help_text='Prices typed for a grant with no ticker, [{"date": "2026-07-01", "price": "125.00"}]',
    )
    equity_vesting_stopped_on = models.DateField(
        null=True, blank=True,
        help_text="Day the grant stopped vesting, when it is not the role's own last day",
    )
    sign_on = models.DecimalField(max_digits=12, decimal_places=2, default=0, help_text="One-time Sign On Bonus")
    # Per-year sign-on amounts, e.g. [30000, 20000]. Empty means it is all paid in year 1.
    sign_on_schedule = models.JSONField(default=list, blank=True)
    benefits_value = models.DecimalField(max_digits=12, decimal_places=2, default=0, help_text="Estimated Annual Benefits Value")
    benefit_items = models.JSONField(default=list, blank=True, help_text="Benefit item breakdown used to derive annual benefits value")
    pto_days = models.IntegerField(default=15)
    is_unlimited_pto = models.BooleanField(default=False, help_text="Offer includes unlimited PTO")
    unlimited_pto_planning_days = models.PositiveSmallIntegerField(default=20, db_default=20, help_text="Days you would realistically take under an unlimited policy, used for scoring")
    sick_leave_days = models.IntegerField(default=0)
    sick_leave_included_in_unlimited_pto = models.BooleanField(default=True)
    holiday_days = models.IntegerField(default=11)
    pto_rollover_enabled = models.BooleanField(default=False, help_text="Carry the year-end balance into next year, a shortfall included")
    pto_rollover_max_days = models.PositiveSmallIntegerField(default=0, help_text="Ceiling on the unused days that carry. 0 means no ceiling.")
    pto_rollover_from_year = models.PositiveSmallIntegerField(default=0, help_text="First year the carry lands in. 0 carries with no restriction.")
    pto_rollover_expires_month = models.PositiveSmallIntegerField(default=0, help_text="Month the carried days lapse, 1-12. 0 means they never lapse.")
    pto_accrual_days_per_year = models.PositiveSmallIntegerField(default=0, help_text="Extra days granted per completed year of service. 0 means the allowance never grows.")
    pto_accrual_max_days = models.PositiveSmallIntegerField(default=0, help_text="Ceiling on the days tenure can add. 0 means no ceiling.")
    pto_hours_per_day = models.DecimalField(max_digits=4, decimal_places=2, default=8, help_text="Hours one PTO day is worth, for policies quoted in hours")
    is_current = models.BooleanField(default=False, help_text="Is this your current role?")
    raise_history = models.JSONField(default=list, blank=True, help_text="List of raise events [{id, date, type, base_before, base_after, bonus_before, bonus_after, equity_before, equity_after, label, notes}]")
    deadline = models.DateField(null=True, blank=True)
    # When you would actually start. The first bonus is pro-rated from here, not from today.
    expected_start_date = models.DateField(null=True, blank=True)
    final_decision_reasoning = models.TextField(blank=True)
    final_decision_status = models.CharField(max_length=20, default='PENDING')
    negotiation_rounds = models.JSONField(default=list, blank=True)
    risk_notes = models.TextField(blank=True)
    
    health_premium_monthly = models.DecimalField(max_digits=10, decimal_places=2, default=0, help_text="Monthly Health Insurance Premium")
    hsa_employer_contribution = models.DecimalField(max_digits=10, decimal_places=2, default=0, help_text="Annual Employer HSA Contribution")
    health_plan_type = models.CharField(max_length=50, blank=True, default='', help_text="Health Plan Type, e.g. HDHP, PPO")
    health_oop_max = models.DecimalField(max_digits=10, decimal_places=2, default=0, help_text="Annual Health Out-of-Pocket Maximum")
    forty_one_k_match_percent = models.DecimalField(max_digits=5, decimal_places=2, default=0, help_text="Employer 401(k) Match Percentage (e.g. 50.00 for 50%)")
    forty_one_k_max_match = models.DecimalField(max_digits=5, decimal_places=2, default=0, help_text="Maximum Employee 401(k) Contribution matched (e.g. 6.00 for 6%)")
    relocation_bonus = models.DecimalField(max_digits=12, decimal_places=2, default=0, help_text="One-time Relocation or Signing Perk Cash Value")

    # Paycheck Schedule & Benefits Detail
    paychecks_per_year = models.IntegerField(default=26, help_text="Number of paychecks per year (e.g. 26 or 27)")
    health_premium_paycheck = models.DecimalField(max_digits=10, decimal_places=2, default=0, help_text="Medical premium per paycheck")
    dental_premium_paycheck = models.DecimalField(max_digits=10, decimal_places=2, default=0, help_text="Dental premium per paycheck")
    vision_premium_paycheck = models.DecimalField(max_digits=10, decimal_places=2, default=0, help_text="Vision premium per paycheck")
    health_deductible = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    health_family_oop_max = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    health_pcp_copay = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    health_specialist_copay = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    dental_plan_name = models.CharField(max_length=100, blank=True, default='')
    dental_monthly_premium = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    dental_annual_max = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    dental_deductible = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    vision_plan_name = models.CharField(max_length=100, blank=True, default='')
    vision_monthly_premium = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    vision_frames_allowance = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    vision_contacts_allowance = models.DecimalField(max_digits=10, decimal_places=2, default=0)

    # Dependent Coverage Fields
    has_dependents = models.BooleanField(default=False)
    dependent_coverage_tier = models.CharField(max_length=50, blank=True, default='EMPLOYEE_SPOUSE')
    dependent_count = models.IntegerField(default=0)
    health_family_deductible = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    dependent_health_premium_paycheck = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    dependent_dental_premium_paycheck = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    dependent_vision_premium_paycheck = models.DecimalField(max_digits=10, decimal_places=2, default=0)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Offer for {self.application}"


class OfferDecisionSnapshot(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='offer_decision_snapshots')
    offer = models.ForeignKey(Offer, on_delete=models.CASCADE, related_name='decision_snapshots')
    title = models.CharField(max_length=255, blank=True)
    notes = models.TextField(blank=True)
    decision_score = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        validators=[MinValueValidator(0)],
    )
    rank = models.PositiveSmallIntegerField(null=True, blank=True)
    total_comp = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    adjusted_value = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    monthly_rent = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    commute_cost_annual = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    tax_snapshot = models.JSONField(default=dict, blank=True)
    score_categories = models.JSONField(default=list, blank=True)
    offer_snapshot = models.JSONField(default=dict, blank=True)
    adjustment_snapshot = models.JSONField(default=dict, blank=True)
    is_locked = models.BooleanField(default=False)
    captured_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-captured_at']

    def __str__(self):
        return self.title or f"Decision snapshot for offer {self.offer_id}"


class InterviewDebrief(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='interview_debriefs'
    )
    application = models.ForeignKey(
        'career.Application', on_delete=models.CASCADE, related_name='debriefs'
    )
    # Stage key from the user's configured application_stages, e.g. ROUND_1.
    stage = models.CharField(max_length=50)
    interview_date = models.DateField(null=True, blank=True)
    questions_asked = models.TextField(blank=True)
    went_well = models.TextField(blank=True)
    weak_areas = models.TextField(blank=True)
    interviewer_notes = models.TextField(blank=True)
    # 1-5. Range is enforced in the serializer; no DB CHECK, which this engine rejects.
    confidence = models.SmallIntegerField(null=True, blank=True)
    next_steps = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['interview_date', 'created_at']
        indexes = [models.Index(fields=['user', 'application'], name='career_debrief_app_idx')]

    def __str__(self):
        return f"{self.application.role_title} - {self.stage}"


class StockPrice(models.Model):
    """Latest known price for a ticker, kept once per user rather than once per offer."""

    SOURCE_MANUAL = 'MANUAL'
    SOURCE_API = 'API'
    SOURCE_CHOICES = [
        (SOURCE_MANUAL, 'Entered by hand'),
        (SOURCE_API, 'Fetched from a market data provider'),
    ]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='stock_prices')
    symbol = models.CharField(max_length=12, help_text="Ticker, stored uppercase")
    price = models.DecimalField(max_digits=12, decimal_places=4, validators=[MinValueValidator(0)])
    as_of = models.DateField(help_text="The date this price is good for")
    source = models.CharField(max_length=10, choices=SOURCE_CHOICES, default=SOURCE_MANUAL)
    note = models.CharField(max_length=200, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['symbol']
        constraints = [
            models.UniqueConstraint(fields=['user', 'symbol'], name='unique_stock_price_per_user_symbol'),
        ]

    def save(self, *args, **kwargs):
        # One row per ticker per user, so a lowercase entry must not create a second one.
        self.symbol = (self.symbol or '').strip().upper()
        return super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.symbol} @ {self.price} ({self.as_of})"


# The scorecard's own categories, so "what mattered" lines up with the weights already set.
DECISION_CRITERIA = ('financial', 'benefits', 'workLife', 'trajectory', 'location', 'brand', 'visa')

CONCERN_OUTCOMES = ('REAL', 'AVOIDED', 'UNCLEAR')

CRITERION_VERDICTS = ('BETTER', 'AS_EXPECTED', 'WORSE')


class StockPriceHistory(models.Model):
    """Every price recorded for a ticker, so a grant's value can be traced over time."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='stock_price_history')
    symbol = models.CharField(max_length=12, help_text="Ticker, stored uppercase")
    price = models.DecimalField(max_digits=12, decimal_places=4, validators=[MinValueValidator(0)])
    as_of = models.DateField(help_text="The trading day this price belongs to")
    source = models.CharField(max_length=10, choices=StockPrice.SOURCE_CHOICES, default=StockPrice.SOURCE_MANUAL)
    note = models.CharField(max_length=200, blank=True)
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-as_of', 'symbol']
        constraints = [
            # One row per trading day: refetching the same day corrects it rather than stacking up.
            models.UniqueConstraint(
                fields=['user', 'symbol', 'as_of'], name='unique_stock_price_history_per_day'
            ),
        ]

    def __str__(self):
        return f"{self.symbol} @ {self.price} ({self.as_of})"


class OfferDecisionJournal(models.Model):
    """Why an offer was taken or turned down, and how that judgement held up later."""

    DECISION_ACCEPTED = 'ACCEPTED'
    DECISION_DECLINED = 'DECLINED'
    DECISION_CHOICES = [
        (DECISION_ACCEPTED, 'Accepted'),
        (DECISION_DECLINED, 'Declined'),
    ]

    offer = models.OneToOneField('career.Offer', on_delete=models.CASCADE, related_name='decision_journal')
    decision = models.CharField(max_length=10, choices=DECISION_CHOICES)
    decided_on = models.DateField(help_text="When the call was made")
    # A declined offer has no start, so its reviews count from the decision instead.
    started_on = models.DateField(null=True, blank=True)
    reasons = models.TextField(blank=True, help_text="What made this the right call at the time")
    # Kept as one item per worry, so a look-back can mark each one real or avoided on its own.
    concerns = models.JSONField(
        default=list,
        blank=True,
        help_text="[{id, text, outcome}] where outcome is REAL, AVOIDED, UNCLEAR or null",
    )
    criteria = models.JSONField(
        default=list,
        blank=True,
        help_text="Scorecard category keys that drove the call, e.g. ['financial', 'trajectory']",
    )
    reviews = models.JSONField(
        default=list,
        blank=True,
        help_text="[{milestone, completed_on, verdict, notes, criteria_verdicts}]",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-decided_on']

    @property
    def review_anchor(self):
        return self.started_on or self.decided_on

    def __str__(self):
        return f"{self.decision} on {self.decided_on}"
