import re
import logging
import dns.resolver
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import random
from django.conf import settings
from django.template.loader import render_to_string
from django.utils import timezone
from logger import get_app_logger

LOG = get_app_logger("SEND_EMAIL")

# Your existing validation functions remain the same
def validate_email_format(email: str) -> bool:
    regex = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return re.match(regex, email) is not None

def validate_email_domain(email: str) -> bool:
    try:
        domain = email.split('@')[1]
        dns.resolver.resolve(domain, 'MX')
        return True
    except (dns.resolver.NoAnswer, dns.resolver.NXDOMAIN, dns.resolver.Timeout):
        return False

def verify_email_smtp(email: str) -> bool:
    try:
        domain = email.split('@')[1]
        mx_records = dns.resolver.resolve(domain, 'MX')
        mx_record = str(mx_records[0].exchange).strip()

        with smtplib.SMTP(timeout=10) as server:
            server.connect(mx_record)
            server.helo(server.local_hostname)
            server.mail('test@example.com')
            code, _ = server.rcpt(email)
            return code == 250
    except Exception as e:
        LOG.error(f"SMTP verification failed: {e}")
        return False

def generate_otp(length: int = 6) -> str:
    return ''.join(random.choices('0123456789', k=length))

def send_email(email: str, otp: int, username: str, is_resend: bool = False) -> dict:
    print("send email")
    """
    Send or resend OTP verification email with Gmail SMTP.
    """
    if not validate_email_format(email):
        return {"status": False, "message": "Invalid email format"}

    if not validate_email_domain(email):
        return {"status": False, "message": "Email domain is not valid"}

    current_time = timezone.now()
    context = {
        'username': username or 'User',
        'otp': otp,
        'current_time': current_time.strftime("%Y-%m-%d %H:%M:%S"),
    }

    msg = MIMEMultipart('alternative')
    msg['Subject'] = 'Verify Your Account' if not is_resend else 'Resend OTP for Your Account'
    msg['From'] = settings.EMAIL_HOST_USER
    msg['To'] = email

    text_content = render_to_string('emails/verification_email.txt', context)
    html_content = render_to_string('emails/verification_email.html', context)

    msg.attach(MIMEText(text_content, 'plain'))
    msg.attach(MIMEText(html_content, 'html'))

    try:
        with smtplib.SMTP('smtp.gmail.com', 587) as server:
            server.starttls()
            server.login(settings.EMAIL_HOST_USER, settings.EMAIL_HOST_PASSWORD)
            server.send_message(msg)
            
        return {"status": True, "message": "Email sent successfully"}
    except Exception as e:
        LOG.error(f"Failed to send email: {e}")
        return {"status": False, "message": f"Failed to send verification email: {str(e)}"}

def send_otp_email(email: str, otp: int, username: str) -> dict:
    return send_email(email, otp, username, is_resend=False)

def resend_otp_email(email: str, otp: int, username: str) -> dict:
    print("resend_otp_email")
    return send_email(email, otp, username, is_resend=True)

# import re
# import logging
# import dns.resolver
# import smtplib
# import random
# from django.conf import settings
# from django.core.mail import EmailMultiAlternatives
# from django.template.loader import render_to_string
# from django.utils import timezone
# from logger import get_app_logger

# LOG = get_app_logger("SEND_EMAIL")

# def validate_email_format(email: str) -> bool:
#     """
#     Validate email format using regex.
#     """
#     regex = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
#     return re.match(regex, email) is not None

# def validate_email_domain(email: str) -> bool:
#     """
#     Check if email domain has valid MX records.
#     """
#     try:
#         domain = email.split('@')[1]
#         dns.resolver.resolve(domain, 'MX')
#         return True
#     except (dns.resolver.NoAnswer, dns.resolver.NXDOMAIN, dns.resolver.Timeout):
#         return False

# def verify_email_smtp(email: str) -> bool:
#     """
#     Verify email address via SMTP protocol.
#     """
#     try:
#         domain = email.split('@')[1]
#         mx_records = dns.resolver.resolve(domain, 'MX')
#         mx_record = str(mx_records[0].exchange).strip()

#         with smtplib.SMTP(timeout=10) as server:
#             server.connect(mx_record)
#             server.helo(server.local_hostname)
#             server.mail('test@example.com')  # Use a test sender email
#             code, _ = server.rcpt(email)
#             return code == 250
#     except Exception as e:
#         LOG.error(f"SMTP verification failed: {e}")
#         return False

# def generate_otp(length: int = 6) -> str:
#     """
#     Generate a numeric One-Time Password.
#     """
#     return ''.join(random.choices('0123456789', k=length))

# def send_email(email: str, otp: int, username: str, is_resend: bool = False) -> dict:
#     """
#     Send or resend OTP verification email with validation.

#     Args:
#         email (str): Recipient email address.
#         otp (int): OTP to send.
#         username (str): User's username.
#         is_resend (bool): Flag for resend functionality.

#     Returns:
#         dict: Verification result with status and message.
#     """
#     # Validate email format and domain
#     if not validate_email_format(email):
#         return {"status": False, "message": "Invalid email format"}

#     if not validate_email_domain(email):
#         return {"status": False, "message": "Email domain is not valid"}

#     if not verify_email_smtp(email):
#         return {"status": False, "message": "The email address does not exist"}

#     # Prepare email context
#     current_time = timezone.now()
#     context = {
#         'username': username or 'User',
#         'otp': otp,
#         'current_time': current_time.strftime("%Y-%m-%d %H:%M:%S"),
#     }

#     # Render email templates
#     text_content = render_to_string('emails/verification_email.txt', context)
#     html_content = render_to_string('emails/verification_email.html', context)

#     try:
#         # Use Django's EmailMultiAlternatives for sending
#         email_message = EmailMultiAlternatives(
#             subject='Verify Your Account' if not is_resend else 'Resend OTP for Your Account',
#             body=text_content,
#             from_email=settings.DEFAULT_FROM_EMAIL,
#             to=[email]
#         )
#         email_message.attach_alternative(html_content, "text/html")
#         email_message.send(fail_silently=False)

#         return "Email sent successfully"
#     except Exception as e:
#         LOG.error(f"Failed to send email: {e}")
#         return {"status": False, "message": f"Failed to send verification email: {str(e)}"}

# def send_otp_email(email: str, otp: int, username: str) -> dict:
#     """
#     Wrapper for sending OTP email.
#     """
#     return send_email(email, otp, username, is_resend=False)

# def resend_otp_email(email: str, otp: int, username: str) -> dict:
#     """
#     Wrapper for resending OTP email.
#     """
#     return send_email(email, otp, username, is_resend=True)


# import re
# import logging
# import dns.resolver
# import smtplib
# import random
# from django.conf import settings
# from django.core.mail import EmailMultiAlternatives
# from django.template.loader import render_to_string
# from django.utils import timezone
# from logger import get_app_logger
# # logger = logging.getLogger(__name__)
# LOG = get_app_logger("SEND_EMAIL")


# def validate_email_format(email: str) -> bool:
#     """
#     Validate email format using regex.
    
#     Args:
#         email (str): Email address to validate
    
#     Returns:
#         bool: True if email format is valid, False otherwise
#     """
#     regex = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
#     return re.match(regex, email) is not None

# def validate_email_domain(email: str) -> bool:
#     """
#     Check if email domain has valid MX records.
    
#     Args:
#         email (str): Email address to validate
    
#     Returns:
#         bool: True if domain has MX records, False otherwise
#     """
#     try:
#         domain = email.split('@')[1]
#         dns.resolver.resolve(domain, 'MX')
#         return True
#     except (dns.resolver.NoAnswer, dns.resolver.NXDOMAIN, dns.resolver.Timeout):
#         return False

# def verify_email_smtp(email: str) -> bool:
#     """
#     Verify email address via SMTP protocol.
    
#     Args:
#         email (str): Email address to verify
    
#     Returns:
#         bool: True if email can receive mail, False otherwise
#     """
#     try:
#         domain = email.split('@')[1]
#         mx_records = dns.resolver.resolve(domain, 'MX')
#         mx_record = str(mx_records[0].exchange)
        
#         with smtplib.SMTP() as server:
#             server.set_debuglevel(0)
#             server.connect(mx_record)
#             server.helo(server.local_hostname)
#             server.mail('test@example.com')
#             code, _ = server.rcpt(email)
#             return code == 250
#     except Exception as e:
#         logger.error(f"SMTP verification failed: {e}")
#         return False

# def generate_otp(length: int = 6) -> str:
#     """
#     Generate a numeric One-Time Password.
    
#     Args:
#         length (int, optional): Length of OTP. Defaults to 6.
    
#     Returns:
#         str: Generated OTP
#     """
#     return ''.join(random.choices('0123456789', k=length))

# def send_otp_email(email: str, otp: int,username:str):
#     """
#     Send OTP verification email with comprehensive validation.
    
#     Args:
#         email (str): Recipient email address
#         username (str, optional): User's username. Defaults to None.
    
#     Returns:
#         dict: Verification result with status and message
#     """
#     # Validate email
#     if not validate_email_format(email):
#         return {"status": False, "message": "Invalid email format"}
    
#     if not validate_email_domain(email):
#         return {"status": False, "message": "Email domain is not valid"}
    
#     if not verify_email_smtp(email):
#         return {"status": False, "message": "The email address does not exist"}
    
   
    
#     # Prepare email context
#     current_time = timezone.now()
#     context = {
#         'username': username or 'User',
#         'otp': otp,
#         'current_time': current_time.strftime("%Y-%m-%d %H:%M:%S"),
#     }
    
#     # Render email templates
#     text_content = render_to_string('emails/verification_email.txt', context)
#     html_content = render_to_string('emails/verification_email.html', context)
    
#     try:
#         # Use Django's EmailMultiAlternatives for sending
#         email_message = EmailMultiAlternatives(
#             subject='Verify Your Account',
#             body=text_content,
#             from_email=settings.DEFAULT_FROM_EMAIL,
#             to=[email]
#         )
        
#         # Attach HTML alternative
#         email_message.attach_alternative(html_content, "text/html")
        
#         # Send email
#         email_message.send(fail_silently=False)
        
#         return "Email sent successfully"
    
#     except Exception as e:
#         return {
#             "status": False, 
#             "message": f"Failed to send verification email: {str(e)}"
#         }


# def resend_otp_email(email: str, otp: int,username:str):
#     """
#     Send OTP verification email with comprehensive validation.
    
#     Args:
#         email (str): Recipient email address
#         username (str, optional): User's username. Defaults to None.
    
#     Returns:
#         dict: Verification result with status and message
#     """
#     # Validate email
#     if not validate_email_format(email):
#         return {"status": False, "message": "Invalid email format"}
    
#     if not validate_email_domain(email):
#         return {"status": False, "message": "Email domain is not valid"}
    
#     if not verify_email_smtp(email):
#         return {"status": False, "message": "The email address does not exist"}
    
   
    
#     # Prepare email context
#     current_time = timezone.now()
#     context = {
#         'username': username or 'User',
#         'otp': otp,
#         'current_time': current_time.strftime("%Y-%m-%d %H:%M:%S"),
#     }
    
#     # Render email templates
#     text_content = render_to_string('emails/verification_email.txt', context)
#     html_content = render_to_string('emails/verification_email.html', context)
    
#     try:
#         # Use Django's EmailMultiAlternatives for sending
#         email_message = EmailMultiAlternatives(
#             subject='Verify Your Account',
#             body=text_content,
#             from_email=settings.DEFAULT_FROM_EMAIL,
#             to=[email]
#         )
        
#         # Attach HTML alternative
#         email_message.attach_alternative(html_content, "text/html")
        
#         # Send email
#         email_message.send(fail_silently=False)
        
#         return "Email sent successfully"
    
#     except Exception as e:
#         return {
#             "status": False, 
#             "message": f"Failed to send verification email: {str(e)}"
#         }

