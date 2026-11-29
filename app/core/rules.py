from datetime import timedelta

# Çalışma saatleri ve randevu başlangıçları bu adımlarla ilerler.
SLOT_MINUTES = 15
# Bugünden en fazla bu kadar takvim günü sonrasına randevu alınabilir.
MAX_ADVANCE_DAYS = 30
# Müşteri, başlangıca en az bu kadar süre kala iptal edebilir.
CANCELLATION_NOTICE = timedelta(hours=2)
