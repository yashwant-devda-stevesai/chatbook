from enum import Enum


class BookPlans(Enum):
    """Available User subscriptions"""
    BASIC = "BASIC"
    LEARNER = "LEARNER"
    EXAMINER = "EXAMINER"
